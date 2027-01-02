from datetime import datetime, time, timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.fields import Domain

from .common import clinic_today, time_label, to_clinic_time, to_utc
from .res_company import PAYMENT_JOURNALS
from .sale_order import PHARMACY

EXPIRY_DAYS = 30
KENNEL_DAYS = 14


class Dashboard(models.AbstractModel):
    """Numbers for the clinic's owner. Nothing is stored: everything comes from real bills and bookings."""
    _name = 'pashu.dashboard'
    _description = 'Clinic Dashboard'

    @api.model
    def dashboard(self, date_from=None, date_to=None):
        """API: how the clinic did between two dates. Without dates, the last 30 days."""
        if not self.env.su and not self.env.user.has_group('pashumitra.group_manager'):
            raise AccessError(self.env._("Only the clinic manager can see the dashboard."))
        date_to = fields.Date.to_date(date_to) or clinic_today()
        date_from = fields.Date.to_date(date_from) or date_to - timedelta(days=29)
        sudo = self.sudo().with_company(self.env['res.company']._get_clinic())
        income, products = sudo._get_income(date_from, date_to)
        received = sudo._get_received(date_from, date_to)
        owed = sudo._get_owed()
        enquiries = sudo._get_enquiries(date_from, date_to)
        return {
            'date_from': fields.Date.to_string(date_from),
            'date_to': fields.Date.to_string(date_to),
            'income': round(sum(income.values()), 2),
            'gst': sudo._get_gst(date_from, date_to),
            'income_by_service': [
                {'type': kind, 'name': self._get_type_label(kind), 'income': round(amount, 2)}
                for kind, amount in sorted(income.items(), key=lambda item: -item[1]) if amount],
            'received': round(sum(received.values()), 2),
            'received_by_method': [{'method': method, 'amount': amount} for method, amount in received.items()],
            'owed': round(sum(bill['due'] for bill in owed), 2),
            'who_owes': owed,
            'best_sellers': products[:5],
            'kennels_filled_percent': sudo._get_kennels_filled(date_from, date_to),
            'enquiries': enquiries,
        }

    @api.model
    def _get_type_label(self, kind):
        if kind == 'pharmacy':
            return self.env._("Pharmacy")
        return dict(self.env['product.template']._fields['clinic_type']._description_selection(self.env)).get(
            kind, self.env._("Other"))

    @api.model
    def _invoice_lines(self, date_from, date_to):
        return Domain([
            ('company_id', '=', self.env.company.id), ('parent_state', '=', 'posted'),
            ('move_id.move_type', 'in', ('out_invoice', 'out_refund')),
            ('date', '>=', date_from), ('date', '<=', date_to)])

    @api.model
    def _get_income(self, date_from, date_to):
        """Income before GST for each service, and the pharmacy products sold.

        An advance counts as money received, but as income only once the bill is confirmed.
        """
        income, products = {}, []
        lines = self._invoice_lines(date_from, date_to) & Domain([
            ('display_type', '=', 'product'), ('product_id', '!=', False)])
        for product, balance, lines in self.env['account.move.line']._read_group(
                lines, ['product_id'], ['balance:sum', 'id:recordset']):
            is_pharmacy = product.clinic_type in PHARMACY
            kind = 'pharmacy' if is_pharmacy else product.clinic_type or 'other'
            income[kind] = income.get(kind, 0) - balance
            if is_pharmacy:
                sold = sum(-l.quantity if l.move_id.move_type == 'out_refund' else l.quantity for l in lines)
                products.append({'id': product.id, 'name': product.name, 'sold': sold, 'income': round(-balance, 2)})
        products.sort(key=lambda p: (-p['sold'], p['name']))
        return income, products

    @api.model
    def _get_gst(self, date_from, date_to):
        lines = self._invoice_lines(date_from, date_to) & Domain('tax_line_id', '!=', False)
        [(balance,)] = self.env['account.move.line']._read_group(lines, [], ['balance:sum'])
        return round(-(balance or 0), 2)

    @api.model
    def _get_received(self, date_from, date_to):
        received = dict.fromkeys(PAYMENT_JOURNALS, 0)
        methods = {code: method for method, (code, _name, _kind) in PAYMENT_JOURNALS.items()}
        payments = self.env['account.payment'].search([
            ('company_id', '=', self.env.company.id), ('state', 'in', ('in_process', 'paid')),
            ('partner_type', '=', 'customer'), ('date', '>=', date_from), ('date', '<=', date_to)])
        for payment in payments:
            method = methods.get(payment.journal_id.code, 'other')
            sign = 1 if payment.payment_type == 'inbound' else -1
            received[method] = received.get(method, 0) + sign * payment.amount
        return received

    @api.model
    def _get_owed(self):
        """All unpaid bills, whatever their date."""
        invoices = self.env['account.move'].search([
            ('company_id', '=', self.env.company.id), ('state', '=', 'posted'), ('move_type', '=', 'out_invoice'),
            ('amount_residual', '>', 0)], order='amount_residual desc')
        return [{
            'bill_id': invoice.line_ids.sale_line_ids.order_id[:1].id,
            'number': invoice.name,
            'owner_id': invoice.partner_id.id,
            'owner': invoice.partner_id.name,
            'phone': invoice.partner_id.phone,
            'for': ", ".join(dict.fromkeys(
                self._get_type_label(line.product_id.clinic_type)
                for line in invoice.invoice_line_ids if line.product_id)),
            'day': fields.Date.to_string(invoice.invoice_date),
            'due': invoice.amount_residual,
        } for invoice in invoices]

    @api.model
    def _get_kennels_filled(self, date_from, date_to):
        """Share of all kennel nights that were booked."""
        end = date_to + timedelta(days=1)
        nights = self.env['pashu.kennel'].search_count([]) * (end - date_from).days
        stays = self.env['pashu.boarding'].search([
            ('state', '!=', 'cancelled'), ('check_in', '<', end), ('check_out', '>', date_from)])
        booked = sum((min(stay.check_out, end) - max(stay.check_in, date_from)).days for stay in stays)
        return round(100 * booked / nights, 1) if nights else 0

    @api.model
    def _get_enquiries(self, date_from, date_to):
        """Enquiries received in these dates, and how many have paid something since."""
        leads = self.env['crm.lead'].with_context(active_test=False).search([
            ('enquiry_source', '!=', False),
            ('create_date', '>=', to_utc(datetime.combine(date_from, time()))),
            ('create_date', '<', to_utc(datetime.combine(date_to + timedelta(days=1), time())))])
        bills = self.env['sale.order'].search([('opportunity_id', 'in', leads.ids), ('state', '=', 'sale')])
        paying = len(bills.filtered(lambda bill: bill._get_paid_amount() > 0).opportunity_id)
        return {'total': len(leads), 'paying': paying, 'percent': round(100 * paying / len(leads)) if leads else 0}

    # ---- Alerts ----

    @api.model
    def alerts(self):
        """API: what needs attention now. Stock alerts are for the manager, the rest for all staff."""
        if not self.env.su and not self.env.user.has_group('pashumitra.group_staff'):
            raise AccessError(self.env._("Only clinic staff can see the alerts."))
        sudo = self.sudo().with_company(self.env['res.company']._get_clinic())
        alerts = sudo._get_leave_alerts() + sudo._get_vaccine_alerts() + sudo._get_kennel_alerts()
        alerts += sudo._get_reminder_alerts()
        if self.env.su or self.env.user.has_group('pashumitra.group_manager'):
            alerts += sudo._get_stock_alerts() + sudo._get_expiry_alerts()
        return sorted(alerts, key=lambda alert: alert['level'] != 'urgent')

    @api.model
    def _alert(self, kind, level, title, message, records, day=None):
        return {
            'kind': kind, 'level': level, 'title': title, 'message': message,
            'day': fields.Date.to_string(day) if day else False,
            'model': records._name, 'ids': records.ids,
        }

    @api.model
    def _get_leave_alerts(self):
        Appointment = self.env['pashu.appointment']
        return [self._alert(
            'leave', 'urgent', self.env._("%s is on leave", conflict['staff']),
            self.env._("Move %(pet)s's %(time)s appointment on %(day)s.", pet=conflict['pet'], time=conflict['time'],
                       day=fields.Date.to_date(conflict['day']).strftime('%d %b').lstrip('0')),
            Appointment.browse(conflict['id']), fields.Date.to_date(conflict['day']),
        ) for conflict in Appointment.leave_conflicts()]

    @api.model
    def _get_vaccine_alerts(self):
        today, alerts = clinic_today(), []
        due = self.env['pashu.vaccination'].search([
            ('is_latest', '=', True), ('pet_id.active', '=', True),
            ('next_due_on', '<=', today + timedelta(days=7))], order='next_due_on')
        overdue = due.filtered(lambda v: v.next_due_on < today)
        for level, title, doses in (
                ('urgent', self.env._("Vaccines overdue"), overdue),
                ('soon', self.env._("Vaccines due this week"), due - overdue)):
            if doses:
                names = ", ".join(dict.fromkeys(doses.pet_id.mapped('name')))
                alerts.append(self._alert('vaccine', level, title, names, doses, doses[0].next_due_on))
        return alerts

    @api.model
    def _get_kennel_alerts(self):
        """Days in the next two weeks when every dog or cat kennel is taken."""
        today, alerts = clinic_today(), []
        days = [today + timedelta(days=n) for n in range(KENNEL_DAYS)]
        for species, label in self.env['pashu.kennel']._fields['species']._description_selection(self.env):
            kennels = self.env['pashu.kennel'].search([('species', '=', species)])
            stays = self.env['pashu.boarding'].search([
                ('kennel_id', 'in', kennels.ids), ('state', '!=', 'cancelled'),
                ('check_in', '<=', days[-1]), ('check_out', '>', today)])
            full = [day for day in days if kennels and len(
                stays.filtered(lambda s: s.check_in <= day < s.check_out).kennel_id) == len(kennels)]
            if full:
                alerts.append(self._alert(
                    'kennel', 'soon', self.env._("%s kennels full", label),
                    ", ".join(day.strftime('%d %b').lstrip('0') for day in full), kennels, full[0]))
        return alerts

    @api.model
    def _get_reminder_alerts(self):
        """Owners to remind today about tomorrow's appointment."""
        tomorrow = clinic_today() + timedelta(days=1)
        return [self._alert(
            'reminder', 'soon', self.env._("Remind %s", a.owner_id.name),
            self.env._("%(pet)s: %(service)s tomorrow at %(time)s. Phone %(phone)s.", pet=a.pet_id.name,
                       service=a.service_id.name, time=time_label(to_clinic_time(a.start)), phone=a.owner_phone or "-"),
            a, tomorrow,
        ) for a in self.env['pashu.appointment'].search([
            ('state', '=', 'booked'), ('start', '>=', to_utc(datetime.combine(tomorrow, time()))),
            ('start', '<', to_utc(datetime.combine(tomorrow + timedelta(days=1), time())))], order='start')]

    @api.model
    def _get_stock_alerts(self):
        """Products at or below the minimum in Odoo's reordering rules. Expired stock doesn't count."""
        warehouse, alerts = self.env.company._get_warehouse(), []
        for rule in self.env['stock.warehouse.orderpoint'].search([('warehouse_id', '=', warehouse.id)]):
            left = rule.product_id.with_context(warehouse_id=warehouse.id).free_qty
            if left <= rule.product_min_qty:
                alerts.append(self._alert(
                    'low_stock', 'urgent', self.env._("Low stock"),
                    self.env._("%(product)s: %(left)g left", product=rule.product_id.name, left=left), rule.product_id))
        return alerts

    @api.model
    def _get_expiry_alerts(self):
        today = clinic_today()
        quants = self.env['stock.quant'].search([
            ('company_id', '=', self.env.company.id), ('location_id.usage', '=', 'internal'), ('quantity', '>', 0),
            ('expiration_date', '<', to_utc(datetime.combine(today + timedelta(days=EXPIRY_DAYS + 1), time()))),
        ], order='expiration_date')
        alerts = []
        for quant in quants:
            day = to_clinic_time(quant.expiration_date).date()
            expired = day < today
            alerts.append(self._alert(
                'expiry', 'urgent' if expired else 'soon',
                self.env._("Expired") if expired else self.env._("Expires soon"),
                self.env._("%(product)s, batch %(batch)s: %(left)g left", product=quant.product_id.name,
                           batch=quant.lot_id.name, left=quant.quantity), quant.lot_id, day))
        return alerts
