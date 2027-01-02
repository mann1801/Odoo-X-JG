"""A clinic bill is an Odoo sales order. Confirming it delivers the stock and posts a GST invoice."""

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .common import clinic_today, to_clinic_time
from .lists import PAGE_SIZE, get_page
from .res_company import PAYMENT_JOURNALS

PHARMACY = ('medicine', 'vaccine', 'food')
CARE = ('grooming', 'boarding')  # shown apart from medical and pharmacy items on the bill
SECTIONS = {  # key: (title, sequence on the bill)
    'medical': ("Medical and pharmacy", 100),
    'care': ("Grooming and boarding", 200),
}
PLAN_PHARMACY_DISCOUNT = 10
BILL_STATES = [
    ('draft', 'Draft'),
    ('advance_paid', 'Advance Paid'),
    ('to_pay', 'To Pay'),
    ('paid', 'Paid'),
    ('cancelled', 'Cancelled'),
]


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    pet_id = fields.Many2one('pashu.pet', index='btree_not_null', ondelete='restrict')
    appointment_id = fields.Many2one('pashu.appointment', index='btree_not_null', ondelete='set null')
    boarding_id = fields.Many2one('pashu.boarding', 'Stay', index='btree_not_null', ondelete='set null')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    bill_state = fields.Selection(BILL_STATES, compute='_compute_bill_state')

    @api.depends('state', 'invoice_ids.state', 'invoice_ids.amount_residual', 'amount_total')
    def _compute_bill_state(self):
        clinic = self.env['res.company']._get_clinic()
        for order in self:
            bill = order.sudo()
            if bill.company_id != clinic:
                order.bill_state = False
            elif bill.state == 'cancel':
                order.bill_state = 'cancelled'
            elif invoices := bill._get_final_invoices():
                order.bill_state = 'to_pay' if sum(invoices.mapped('amount_residual')) else 'paid'
            else:
                order.bill_state = 'advance_paid' if bill._get_paid_amount() else 'draft'

    # ---- Helpers ----

    def _get_bill(self):
        """Check the user may bill, and return the order with the rights it needs.

        The front desk can't open Odoo's accounts or stock. They only reach them through these methods.
        """
        if not self.env.su and not self.env.user.has_group('pashumitra.group_front_desk'):
            raise AccessError(self.env._("Only the front desk and the manager can work with bills."))
        clinic = self.env['res.company']._get_clinic()
        order = self.sudo().with_company(clinic)
        if any(bill.company_id != clinic for bill in order):
            raise UserError(self.env._("This is not a clinic bill."))
        return order

    def _lock(self):
        """If two people use the same bill at once, the second waits and then sees the first one's change."""
        self.ensure_one()
        self.flush_recordset()
        self.env.cr.execute('UPDATE sale_order SET write_date = write_date WHERE id = %s', [self.id])

    def _get_final_invoices(self):
        """Posted invoices for the bill itself, leaving out advances."""
        return self.invoice_ids.filtered(
            lambda m: m.state == 'posted' and m.move_type == 'out_invoice' and not m._is_downpayment())

    def _get_paid_amount(self):
        invoices = self.invoice_ids.filtered(lambda m: m.state == 'posted')
        return sum(invoices.mapped('amount_total_signed')) - sum(invoices.mapped('amount_residual_signed'))

    def _check_open(self):
        self.ensure_one()
        if self.bill_state not in ('draft', 'advance_paid'):
            raise UserError(self.env._("This bill is already confirmed, so its items can't be changed."))

    def _check_not_cancelled(self, appointments, stays):
        for record in [*appointments, *stays]:
            if record.state in ('cancelled', 'no_show'):
                raise UserError(self.env._("%s was cancelled or missed, so it can't be billed.", record.display_name))

    def _get_plan_discount(self, product, pet, day, dose_no=0):
        """Annual Wellness Plan: free consultations and booster shots, and 10% off the pharmacy."""
        if not pet or not pet._has_plan_on(day):
            return 0
        if product.clinic_type == 'consultation':
            return 100
        if product.clinic_type == 'vaccine' and dose_no > product.series_doses:
            return 100
        return PLAN_PHARMACY_DISCOUNT if product.clinic_type in PHARMACY else 0

    def _add_bill_line(self, product, quantity, pet, day, title=None, dose_no=0, **links):
        self.ensure_one()
        section, sequence = SECTIONS['care' if product.clinic_type in CARE else 'medical']
        if not self.order_line.filtered(lambda l: l.display_type == 'line_section' and l.sequence == sequence):
            self.env['sale.order.line'].create({
                'order_id': self.id, 'display_type': 'line_section', 'name': section, 'sequence': sequence})
        name = " - ".join(filter(None, [title or product.name, pet.name]))
        discount = self._get_plan_discount(product, pet, day, dose_no)
        if discount:
            name += "\n" + self.env._("Wellness Plan: %s%% off", discount)
        return self.env['sale.order.line'].create({
            'order_id': self.id,
            'product_id': product.id,
            'product_uom_qty': quantity,
            'name': name,
            'discount': discount,
            'pet_id': pet.id,
            'sequence': sequence + 1,
            **links,
        })

    def _remove_empty_sections(self):
        for _title, sequence in SECTIONS.values():
            lines = self.order_line.filtered(lambda l: sequence <= l.sequence <= sequence + 1)
            if all(line.display_type for line in lines):
                lines.unlink()

    def _add_appointment(self, appointment):
        """The service, then the medicines and vaccines from its vet visit."""
        pet, day = appointment.pet_id, appointment.start.date()
        links = {'appointment_id': appointment.id}
        self._add_bill_line(appointment.service_id, 1, pet, day, **links)
        for medicine in appointment.visit_ids.prescription_ids:
            self._add_bill_line(medicine.product_id, medicine.quantity, pet, day, **links)
        for vaccination in appointment.visit_ids.vaccination_ids:
            title = self.env._("%(vaccine)s, dose %(dose)s",
                               vaccine=vaccination.product_id.name, dose=vaccination.dose_no)
            self._add_bill_line(vaccination.product_id, 1, pet, day, title, vaccination.dose_no, **links)
        appointment.sale_order_id = self

    def _add_stay(self, stay):
        service = self.env.ref('pashumitra.service_boarding')
        self._add_bill_line(service, stay.nights, stay.pet_id, stay.check_in, boarding_id=stay.id)
        stay.sale_order_id = self

    # ---- APIs ----

    @api.model
    def create_bill(self, appointment_ids=None, boarding_ids=None, owner_id=None, items=None, refresh=False):
        """API: one bill for an owner's appointments, stays and shop items.

        Calling it again for the same appointment or stay returns the same bill. Pass refresh=True
        to fill it in again after the vet visit or the stay changed.
        `items` is a list like [{'product_id': 1, 'quantity': 2, 'pet_id': 3}].
        """
        bills = self._get_bill()
        appointments = bills.env['pashu.appointment'].browse(appointment_ids or []).exists()
        stays = bills.env['pashu.boarding'].browse(boarding_ids or []).exists()
        if len(appointments) != len(set(appointment_ids or [])) or len(stays) != len(set(boarding_ids or [])):
            raise UserError(self.env._("This appointment or stay no longer exists."))
        owner = (appointments.pet_id.owner_id | stays.pet_id.owner_id
                 | bills.env['res.partner'].browse(owner_id or []).exists())
        if len(owner) != 1:
            raise UserError(self.env._("A bill needs one owner. Make a separate bill for each owner."))
        self._check_not_cancelled(appointments, stays)

        def has_bill(record):
            return record.sale_order_id and record.sale_order_id.state != 'cancel'

        bill = appointments.filtered(has_bill).sale_order_id | stays.filtered(has_bill).sale_order_id
        if len(bill) > 1:
            raise UserError(self.env._("These are already on different bills: %s.", ", ".join(bill.mapped('name'))))
        new = [record for record in [*appointments, *stays] if refresh or not has_bill(record)]
        if bill and (new or items):
            bill._lock()
            bill._check_open()
        if bill and refresh:
            if bill.state != 'draft':
                raise UserError(self.env._("An advance is already paid, so this bill can't be filled in again."))
            bill.order_line.filtered(lambda l: l.appointment_id in appointments or l.boarding_id in stays).unlink()
        if not bill:
            lead = (appointments.lead_id | stays.lead_id).filtered(
                lambda l: l.company_id in (bills.env.company, self.env['res.company']))[:1]
            bill = bills.create({
                'partner_id': owner.id, 'company_id': bills.env.company.id, 'opportunity_id': lead.id,
                'user_id': self.env.uid})
        for record in new:
            if record._name == 'pashu.boarding':
                bill._add_stay(record)
            else:
                bill._add_appointment(record)
        for item in items or []:
            bill._add_item(**item)
        bill._remove_empty_sections()
        return bill.get_bill()

    def _add_item(self, product_id, quantity=1, pet_id=None):
        product = self.env['product.product'].browse(product_id).exists()
        pet = self.env['pashu.pet'].browse(pet_id or []).exists()
        if not product.clinic_type:
            raise UserError(self.env._("Choose a clinic service or product."))
        if quantity <= 0:
            raise UserError(self.env._("The quantity must be more than zero."))
        if pet and pet.owner_id != self.partner_id:
            raise UserError(self.env._("%(pet)s doesn't belong to %(owner)s.", pet=pet.name, owner=self.partner_id.name))
        if product.clinic_type == 'wellness_plan' and not pet:
            raise UserError(self.env._("Choose which pet the Wellness Plan is for."))
        self._add_bill_line(product, quantity, pet, clinic_today())

    def add_item(self, product_id, quantity=1, pet_id=None):
        """API: add a service or a shop item to a bill that isn't confirmed yet."""
        bill = self._get_bill()
        bill._lock()
        bill._check_open()
        bill._add_item(product_id, quantity, pet_id)
        return bill.get_bill()

    def remove_item(self, line_id):
        """API: take one item off a draft bill."""
        bill = self._get_bill()
        bill._lock()
        bill._check_open()
        if bill.state != 'draft':
            raise UserError(self.env._("An advance is already paid, so items can't be removed."))
        line = bill.order_line.filtered(lambda l: l.id == line_id and not l.display_type)
        if not line:
            raise UserError(self.env._("This item is not on the bill."))
        line.unlink()
        bill._remove_empty_sections()
        return bill.get_bill()

    def pay_advance(self, method, percent=50, reference=None):
        """API: take part of a draft bill now, such as 50% when a stay is booked."""
        bill = self._get_bill()
        bill._lock()
        bill._pay_advance(method, percent, clinic_today(), reference)
        return bill.get_bill()

    def _pay_advance(self, method, percent, day, reference=None):
        if self.bill_state != 'draft':
            raise UserError(self.env._("An advance can only be taken once, before the bill is confirmed."))
        if not 0 < percent < 100:
            raise UserError(self.env._("The advance must be between 1% and 99%."))
        if not self.amount_total:
            raise UserError(self.env._("There is nothing to pay on this bill."))
        if self.state == 'draft':
            self.action_confirm()
        wizard = self.env['sale.advance.payment.inv'].create({
            'advance_payment_method': 'percentage', 'amount': percent, 'sale_order_ids': self.ids})
        invoice = wizard._create_invoices(self)
        invoice.invoice_date = day
        invoice.action_post()
        self._register_payment(invoice, invoice.amount_residual, method, day, reference)

    def confirm_bill(self):
        """API: lock the bill, give it an invoice number and take its items out of stock. All or nothing."""
        bill = self._get_bill()
        bill._lock()
        bill._confirm_bill(clinic_today())
        return bill.get_bill()

    def _confirm_bill(self, day):
        self._check_open()
        items = self.order_line.filtered(lambda l: not l.display_type and not l.is_downpayment)
        if not items:
            raise UserError(self.env._("Add at least one item to the bill."))
        self._check_not_cancelled(items.appointment_id, items.boarding_id)
        for line in items.filtered('boarding_id'):  # the stay may have become longer or shorter
            if line.product_uom_qty != line.boarding_id.nights:
                line.product_uom_qty = line.boarding_id.nights
        if self.state != 'sale':
            self.action_confirm()
        self._hand_over_stock()
        invoice = self._create_invoices(final=True)
        invoice.invoice_date = day
        invoice.action_post()
        for line in items.filtered(lambda l: l.product_id.clinic_type == 'wellness_plan'):
            pet, years = line.pet_id, relativedelta(years=int(line.product_uom_qty))
            if pet._has_plan_on(day):
                pet.wellness_end += years
            else:
                pet.write({'wellness_start': day, 'wellness_end': day + years})

    def _hand_over_stock(self):
        """Deliver the medicines and food now. Odoo picks the batch that expires first and skips expired ones."""
        for picking in self.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')):
            picking.action_assign()
            for move in picking.move_ids:
                if move.product_uom_qty > move.quantity:
                    raise UserError(self.env._(
                        "Not enough %(product)s in stock: %(needed)g needed, %(left)g left.",
                        product=move.product_id.name, needed=move.product_uom_qty, left=move.quantity))
            picking.move_ids.picked = True
            picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
            if picking.state != 'done':
                raise UserError(self.env._("The stock for this bill could not be updated."))

    def pay(self, method, amount=None, reference=None):
        """API: record money received for a confirmed bill. Leave `amount` out to pay everything due."""
        bill = self._get_bill()
        bill._lock()
        bill._pay(method, amount, clinic_today(), reference)
        return bill.get_bill()

    def _pay(self, method, amount, day, reference=None):
        if self.bill_state == 'paid':
            raise UserError(self.env._("This bill is already paid."))
        if self.bill_state != 'to_pay':
            raise UserError(self.env._("Confirm the bill before taking the payment."))
        invoice = self._get_final_invoices().filtered('amount_residual')[:1]
        due = invoice.amount_residual
        amount = due if amount is None else amount
        if amount <= 0:
            raise UserError(self.env._("The payment must be more than zero."))
        if self.currency_id.compare_amounts(amount, due) > 0:
            raise UserError(self.env._(
                "The payment of ₹%(amount).2f is more than the ₹%(due).2f still due.", amount=amount, due=due))
        self._register_payment(invoice, amount, method, day, reference)

    def _register_payment(self, invoice, amount, method, day, reference=None):
        if method not in PAYMENT_JOURNALS:
            raise UserError(self.env._("Choose cash, card or UPI."))
        wizard = self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=invoice.ids).create({
                'journal_id': self.company_id._get_payment_journal(method).id,
                'amount': amount,
                'payment_date': day,
                'payment_difference_handling': 'open',
                'communication': " ".join(filter(None, [invoice.name, reference])),
            })
        wizard._create_payments()
        if self.opportunity_id and not self.opportunity_id.stage_id.is_won:
            self.opportunity_id.action_set_won()  # the enquiry became a paying customer

    def get_bill(self):
        """API: the bill, split into medical and grooming items, with GST, payments and stock."""
        self.ensure_one()
        bill = self._get_bill()
        bill.invalidate_recordset(['bill_state'])
        methods = {code: method for method, (code, _name, _kind) in PAYMENT_JOURNALS.items()}
        items = bill.order_line.filtered(lambda l: not l.display_type and not l.is_downpayment)
        invoice = bill._get_final_invoices()[:1]
        paid = bill._get_paid_amount()
        gst = {'CGST': 0, 'SGST': 0, 'IGST': 0}
        for subtotal in (bill.tax_totals or {}).get('subtotals', []):
            for group in subtotal['tax_groups']:
                name = group['group_name'].split('/')[0]  # Odoo calls one of them "SGST/UTGST"
                if name in gst:
                    gst[name] += group['tax_amount_currency']

        def section(key, title):
            lines = items.filtered(lambda l: (l.product_id.clinic_type in CARE) == (key == 'care'))
            return {
                'key': key,
                'title': title,
                'subtotal': sum(lines.mapped('price_subtotal')),
                'items': [{
                    'id': line.id,
                    'product_id': line.product_id.id,
                    'name': line.product_id.name,
                    'details': line.name,
                    'type': line.product_id.clinic_type,
                    'pet': line.pet_id.name,
                    'quantity': line.product_uom_qty,
                    'price': line.price_unit,
                    'discount_percent': line.discount,
                    'gst_percent': sum(line.tax_ids.mapped('amount')),
                    'amount': line.price_subtotal,
                } for line in lines],
            }

        return {
            'id': bill.id,
            'number': invoice.name or bill.name,
            'state': bill.bill_state,
            'day': fields.Date.to_string(invoice.invoice_date or clinic_today()),
            'owner': {'id': bill.partner_id.id, 'name': bill.partner_id.name, 'phone': bill.partner_id.phone},
            'pets': items.pet_id.mapped('name'),
            'sections': [section(key, title) for key, (title, _sequence) in SECTIONS.items()],
            'before_gst': bill.amount_untaxed,
            'cgst': gst['CGST'],
            'sgst': gst['SGST'],
            'igst': gst['IGST'],
            'gst': bill.amount_tax,
            'total': bill.amount_total,
            'paid': paid,
            'due': sum(invoice.mapped('amount_residual')) if invoice else bill.amount_total - paid,
            'payments': [{
                'day': fields.Date.to_string(payment.date),
                'method': methods.get(payment.journal_id.code, 'other'),
                'amount': payment.amount,
                'reference': payment.memo,
            } for payment in bill.invoice_ids._get_reconciled_payments().sorted('id')],
            'stock': self._get_stock(items.product_id),
            'has_stay': bool(items.boarding_id),  # so the screen can offer a 50% advance
            'owner_pets': [{'id': pet.id, 'name': pet.name} for pet in bill.partner_id.pet_ids],
            'pdf_url': f'/pashumitra/bill/{bill.id}.pdf' if invoice else False,
        }

    @api.model
    def get_bills(self, page=1):
        """API: what still needs a bill, and one page of bills, the latest first."""
        bills = self._get_bill()
        since = clinic_today() - relativedelta(days=30)
        not_billed = ['|', ('sale_order_id', '=', False), ('sale_order_id.state', '=', 'cancel')]
        appointments = bills.env['pashu.appointment'].search([
            ('state', 'in', ('checked_in', 'completed')), ('start', '>=', since), *not_billed], order='start desc')
        stays = bills.env['pashu.boarding'].search([
            ('state', '!=', 'cancelled'), ('check_out', '>=', since), *not_billed], order='check_in desc')

        def owner_and_day(appointment):
            return appointment.pet_id.owner_id, to_clinic_time(appointment.start).date()

        to_bill = [{  # one bill for everything this owner's pets came for on one day
            'appointment_ids': group.ids,
            'boarding_ids': [],
            'owner': owner.name,
            'pets': ", ".join(dict.fromkeys(group.pet_id.mapped('name'))),
            'for': ", ".join(dict.fromkeys(group.service_id.mapped('name'))),
            'day': fields.Date.to_string(day),
        } for (owner, day), group in appointments.grouped(owner_and_day).items()]
        to_bill += [{
            'appointment_ids': [],
            'boarding_ids': stay.ids,
            'owner': stay.owner_id.name,
            'pets': stay.pet_id.name,
            'for': self.env._("Boarding, 1 night") if stay.nights == 1 else self.env._(
                "Boarding, %s nights", stay.nights),
            'day': fields.Date.to_string(stay.check_in),
        } for stay in stays]

        domain = [('company_id', '=', bills.env.company.id), ('state', '!=', 'cancel')]
        info, offset = get_page(bills.search_count(domain), page)
        orders = bills.search(domain, order='id desc', offset=offset, limit=PAGE_SIZE)
        return {**info, 'to_bill': to_bill, 'bills': [order._get_summary() for order in orders]}

    def _get_summary(self):
        invoice = self._get_final_invoices()[:1]
        return {
            'id': self.id,
            'number': invoice.name or self.name,
            'state': self.bill_state,
            'owner': self.partner_id.name,
            'phone': self.partner_id.phone,
            'pets': ", ".join(dict.fromkeys(self.order_line.pet_id.mapped('name'))),
            'day': fields.Date.to_string(invoice.invoice_date or to_clinic_time(self.date_order).date()),
            'total': self.amount_total,
            'due': invoice.amount_residual if invoice else self.amount_total - self._get_paid_amount(),
        }

    @api.model
    def _get_stock(self, products):
        """For each stocked product, how many are left and which batch goes first."""
        warehouse = self.env['res.company']._get_clinic()._get_warehouse()
        stock = []
        for product in products.sudo().filtered('is_storable'):
            product = product.with_context(warehouse_id=warehouse.id)
            batches = self.env['stock.quant'].sudo().search([
                ('product_id', '=', product.id), ('location_id', 'child_of', warehouse.lot_stock_id.id),
                ('quantity', '>', 0), '|', ('removal_date', '=', False), ('removal_date', '>', fields.Datetime.now()),
            ], order='removal_date, in_date, id')
            first = batches[:1]
            stock.append({
                'product_id': product.id,
                'product': product.name,
                'left': sum(batches.mapped('quantity')),
                'batch': first.lot_id.name,
                'batch_left': first.quantity,
                'expires_on': fields.Date.to_string(first.expiration_date) if first.expiration_date else False,
            })
        return stock

    # ---- Buttons ----

    def action_confirm_bill(self):
        self.confirm_bill()
        return True

    def _action_open_bill(self):
        return {
            'type': 'ir.actions.act_window', 'name': self.env._("Bill"), 'res_model': 'sale.order',
            'view_mode': 'form', 'res_id': self.id,
        }
