from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import html2plaintext, plaintext2html

from .common import SPECIES, TEMPERAMENTS, time_label, to_clinic_time

OWNER_AND_PET = [
    'contact_name', 'phone', 'pet_name', 'pet_species', 'pet_breed', 'pet_birth_date', 'pet_weight_kg',
    'pet_allergies', 'pet_temperament',
]


class CrmLead(models.Model):
    """An enquiry. The pet's details are kept here until the enquiry becomes a pet record."""
    _inherit = 'crm.lead'

    enquiry_source = fields.Selection([('call', 'Call'), ('walk_in', 'Walk-in'), ('whatsapp', 'WhatsApp')])
    pet_id = fields.Many2one('pashu.pet', index='btree_not_null', ondelete='set null')
    pet_name = fields.Char()
    pet_species = fields.Selection(SPECIES)
    pet_breed = fields.Char()
    pet_birth_date = fields.Date()
    pet_weight_kg = fields.Float('Pet Weight (kg)', digits=(5, 2))
    pet_allergies = fields.Char()
    pet_temperament = fields.Selection(TEMPERAMENTS, default='calm')
    clinic_service_id = fields.Many2one(
        'product.product', 'Service Wanted', index='btree_not_null', ondelete='set null',
        domain="[('clinic_type', 'in', ['consultation', 'grooming', 'boarding', 'wellness_plan', 'puppy_pack'])]")

    clinic_appointment_ids = fields.One2many('pashu.appointment', 'lead_id')
    clinic_stay_ids = fields.One2many('pashu.boarding', 'lead_id')

    @api.model_create_multi
    def create(self, vals_list):
        """Enquiries belong to the clinic's company, so that their bills can link to them."""
        for vals in vals_list:
            if vals.get('enquiry_source') and not vals.get('company_id'):
                vals['company_id'] = self.env['res.company']._get_clinic().id
        return super().create(vals_list)

    def convert(self):
        """API: turn this enquiry into an owner and a pet, without typing anything again.

        An owner who already has this phone number is used again, and so is their pet with the
        same name. Calling it twice returns the same owner and pet.
        """
        self.ensure_one()
        self.check_access('write')
        is_new_owner = is_new_pet = False
        owner, pet = self.pet_id.owner_id or self.partner_id, self.pet_id
        if not pet:
            if not self.pet_name or not self.pet_species:
                raise UserError(self.env._("Add the pet's name, and whether it is a dog or a cat."))
            owner = owner or self._find_owner_by_phone()
            if not owner:
                name = self.contact_name or self.partner_name
                if not name or not self.phone:
                    raise UserError(self.env._("Add the owner's name and phone number."))
                owner = self.env['res.partner'].create({
                    'name': name, 'phone': self.phone, 'email': self.email_from})
                is_new_owner = True
            pet = self.env['pashu.pet'].search([
                ('owner_id', '=', owner.id), ('name', '=ilike', self.pet_name.strip()),
                ('species', '=', self.pet_species)], limit=1)
            if not pet:
                pet = self.env['pashu.pet'].create({
                    'owner_id': owner.id,
                    'name': self.pet_name.strip(),
                    'species': self.pet_species,
                    'breed': self.pet_breed,
                    'birth_date': self.pet_birth_date,
                    'weight_kg': self.pet_weight_kg,
                    'allergies': self.pet_allergies,
                    'temperament': self.pet_temperament or 'calm',
                })
                is_new_pet = True
            self.write({'partner_id': owner.id, 'pet_id': pet.id})
        return {
            'lead_id': self.id,
            'owner_id': owner.id,
            'owner_name': owner.name,
            'pet_id': pet.id,
            'pet_name': pet.name,
            'service_id': self.clinic_service_id.id,
            'service_type': self.clinic_service_id.clinic_type,
            'is_new_owner': is_new_owner,
            'is_new_pet': is_new_pet,
        }

    @api.model
    def enquiries(self):
        """API: the latest enquiries, each with its booking if it has one."""
        self.check_access('read')
        leads = self.with_context(active_test=False).search(
            [('enquiry_source', '!=', False)], order='create_date desc, id desc', limit=200)
        return [lead._get_enquiry() for lead in leads]

    def get_enquiry(self):
        """API: one enquiry, the same way as `enquiries`."""
        self.ensure_one()
        self.check_access('read')
        return self._get_enquiry()

    @api.model
    def save_enquiry(self, values, enquiry_id=None):
        """API: add an enquiry, or change one. Returns it the same way as `enquiries`.

        Once it became a pet record, the owner and pet are changed there. Only the rest is saved here.
        """
        lead = self.with_context(active_test=False).browse(enquiry_id or []).exists()
        allowed = ['clinic_service_id', 'enquiry_source'] + ([] if lead.pet_id else OWNER_AND_PET)
        vals = {name: values[name] or False for name in allowed if name in values}
        if 'notes' in values:
            vals['description'] = plaintext2html(values['notes']) if values['notes'] else False
        if vals.get('phone'):
            digits = ''.join(filter(str.isdigit, vals['phone']))[-10:]
            if len(digits) < 10:
                raise UserError(self.env._("Enter a 10-digit phone number."))
            vals['phone'] = f'+91 {digits[:5]} {digits[5:]}'
        if lead:
            lead.write(vals)
        else:
            if not vals.get('contact_name') or not vals.get('phone') or not vals.get('enquiry_source'):
                raise UserError(self.env._("Add the owner's name, the phone number and how they contacted us."))
            lead = self.create({**vals, 'type': 'opportunity', 'name': vals['contact_name']})
        lead.name = ": ".join(filter(None, [lead.pet_name or lead.contact_name, lead.clinic_service_id.name]))
        return lead._get_enquiry()

    def _get_enquiry(self):
        self.ensure_one()
        booking = self._get_booking()
        return {
            'id': self.id,
            'status': 'booked' if booking else 'new' if self.active else 'lost',
            'contact_name': self.contact_name or self.partner_id.name,
            'phone': self.phone,
            'pet_id': self.pet_id.id,
            'pet_name': self.pet_name,
            'pet_species': self.pet_species,
            'pet_breed': self.pet_breed,
            'pet_birth_date': fields.Date.to_string(self.pet_birth_date) if self.pet_birth_date else False,
            'pet_weight_kg': self.pet_weight_kg,
            'pet_allergies': self.pet_allergies,
            'pet_temperament': self.pet_temperament,
            'clinic_service_id': self.clinic_service_id.id,
            'service': self.clinic_service_id.name,
            'service_type': self.clinic_service_id.clinic_type,
            'enquiry_source': self.enquiry_source,
            'notes': html2plaintext(self.description).strip() if self.description else '',
            'booking': booking,
        }

    def _get_booking(self):
        """The appointment, stay or bill made from this enquiry. Cancelled ones don't count."""
        appointment = self.clinic_appointment_ids.filtered(lambda a: a.state not in ('cancelled', 'no_show'))[:1]
        if appointment:
            start = to_clinic_time(appointment.start)
            return {
                'kind': 'appointment', 'id': appointment.id, 'day': fields.Date.to_string(start.date()),
                'time': time_label(start), 'with': appointment.staff_id.sudo().name, 'state': appointment.state,
                'bill_id': appointment.sale_order_id.id,
            }
        stay = self.clinic_stay_ids.filtered(lambda s: s.state != 'cancelled')[:1]
        if stay:
            return {
                'kind': 'stay', 'id': stay.id, 'day': fields.Date.to_string(stay.check_in), 'time': False,
                'with': stay.kennel_id.name, 'state': stay.state, 'bill_id': stay.sale_order_id.id,
            }
        bill = self.env['sale.order'].sudo().search(
            [('opportunity_id', '=', self.id), ('state', '!=', 'cancel')], limit=1)
        if bill and self.clinic_service_id.clinic_type in ('wellness_plan', 'puppy_pack'):
            return {
                'kind': 'bill', 'id': bill.id, 'day': fields.Date.to_string(to_clinic_time(bill.date_order).date()),
                'time': False, 'with': False, 'state': bill.bill_state, 'bill_id': bill.id,
            }
        return False

    def book(self, start=None, staff_id=None, room_id=None, check_in=None, nights=None, kennel_id=None,
             diet=None, medication=None):
        """API: turn the enquiry into an owner, a pet and a booking, all or nothing.

        A consultation or grooming needs a free slot: `start`, `staff_id` and `room_id`.
        Boarding needs `check_in`, `nights` and `kennel_id`. A plan or pack goes straight to a bill.
        """
        self.ensure_one()
        self.check_access('write')
        if not self.active:
            raise UserError(self.env._("This enquiry is marked as lost. Reopen it first."))
        self._lock_enquiry()
        if self._get_booking():
            raise UserError(self.env._("This enquiry is already booked."))
        service = self.clinic_service_id
        if not service:
            raise UserError(self.env._("Choose what the owner wants first."))
        pet = self.env['pashu.pet'].browse(self.convert()['pet_id'])
        if service.clinic_type in ('consultation', 'grooming'):
            if not (start and staff_id and room_id):
                raise UserError(self.env._("Choose a free time."))
            self.env['pashu.appointment'].create({
                'pet_id': pet.id, 'service_id': service.id, 'lead_id': self.id,
                'start': start, 'staff_id': staff_id, 'room_id': room_id})
        elif service.clinic_type == 'boarding':
            if not (check_in and nights and kennel_id):
                raise UserError(self.env._("Choose the dates and a free kennel."))
            check_in = fields.Date.to_date(check_in)
            self.env['pashu.boarding'].create({
                'pet_id': pet.id, 'kennel_id': kennel_id, 'lead_id': self.id, 'check_in': check_in,
                'check_out': check_in + timedelta(days=nights), 'diet': diet, 'medication': medication})
        else:
            bill = self.env['sale.order'].create_bill(
                owner_id=pet.owner_id.id, items=[{'product_id': service.id, 'pet_id': pet.id}])
            self.env['sale.order'].sudo().browse(bill['id']).opportunity_id = self
        self.env.flush_all()  # a double booking is refused here
        self.invalidate_recordset()
        return self._get_enquiry()

    def _lock_enquiry(self):
        """If two people book the same enquiry at once, the second waits and then sees the booking."""
        self.flush_recordset()
        self.env.cr.execute('UPDATE crm_lead SET write_date = write_date WHERE id = %s', [self.id])

    def _find_owner_by_phone(self):
        """Compare the last 10 digits, so "+91 90000 00001" and "9000000001" are the same number."""
        Partner = self.env['res.partner']
        digits = ''.join(filter(str.isdigit, self.phone or ''))[-10:]
        if len(digits) < 10:
            return Partner
        self.env['res.partner'].flush_model(['phone', 'active'])
        self.env.cr.execute("""
            SELECT id FROM res_partner
             WHERE active AND right(regexp_replace(phone, '[^0-9]', '', 'g'), 10) = %s""", [digits])
        owners = Partner.search([('id', 'in', [row[0] for row in self.env.cr.fetchall()])], order='id')
        return owners.filtered('pet_ids')[:1] or owners[:1]
