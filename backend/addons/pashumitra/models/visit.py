from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Command

from .common import clinic_today, time_label, to_clinic_time


class Visit(models.Model):
    _name = 'pashu.visit'
    _description = 'Vet Visit'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'visited_at desc, id desc'

    appointment_id = fields.Many2one(
        'pashu.appointment', ondelete='restrict', copy=False, domain="[('kind', '=', 'consultation')]",
        help="Leave empty for a walk-in without a booking.")
    pet_id = fields.Many2one(
        'pashu.pet', required=True, index=True, ondelete='restrict',
        compute='_compute_from_appointment', store=True, readonly=False, precompute=True)
    vet_id = fields.Many2one(
        'hr.employee', required=True, index=True, ondelete='restrict', domain="[('clinic_role', '=', 'vet')]",
        compute='_compute_from_appointment', store=True, readonly=False, precompute=True)
    owner_id = fields.Many2one(related='pet_id.owner_id')
    allergies = fields.Char(related='pet_id.allergies')
    visited_at = fields.Datetime('Date', required=True, default=fields.Datetime.now)
    symptoms = fields.Text()
    weight_kg = fields.Float('Weight (kg)', digits=(5, 2))
    diagnosis = fields.Char(required=True, tracking=True)
    notes = fields.Text()
    prescription_ids = fields.One2many('pashu.prescription', 'visit_id')
    vaccination_ids = fields.One2many('pashu.vaccination', 'visit_id')

    _appointment_unique = models.Constraint('UNIQUE (appointment_id)', "This appointment already has a vet visit.")
    _weight_positive = models.Constraint('CHECK (weight_kg >= 0)', "Weight can't be negative.")

    @api.depends('appointment_id')
    def _compute_from_appointment(self):
        for visit in self:
            visit.pet_id = visit.appointment_id.pet_id or visit.pet_id
            visit.vet_id = visit.appointment_id.staff_id or visit.vet_id

    @api.depends('pet_id.name', 'diagnosis')
    def _compute_display_name(self):
        for visit in self:
            visit.display_name = " - ".join(filter(None, [visit.pet_id.name, visit.diagnosis])) or False

    @api.constrains('appointment_id', 'pet_id', 'vet_id')
    def _check_visit(self):
        for visit in self:
            appointment = visit.appointment_id
            if appointment and appointment.kind != 'consultation':
                raise ValidationError(self.env._("A vet visit needs a consultation appointment."))
            if appointment and appointment.pet_id != visit.pet_id:
                raise ValidationError(self.env._("The appointment is for %s.", appointment.pet_id.name))
            if appointment.state in ('cancelled', 'no_show'):
                raise ValidationError(self.env._("This appointment was cancelled or missed. Book it again first."))
            if visit.vet_id.sudo().clinic_role != 'vet':
                raise ValidationError(self.env._("%s is not a vet.", visit.vet_id.sudo().name))

    @api.model_create_multi
    def create(self, vals_list):
        visits = super().create(vals_list)
        visits._update_pet_weight()
        visits.appointment_id.filtered(lambda a: a.state in ('booked', 'checked_in')).action_complete()
        return visits

    def write(self, vals):
        result = super().write(vals)
        if 'weight_kg' in vals or 'visited_at' in vals:
            self._update_pet_weight()
        return result

    def _update_pet_weight(self):
        """Keep the pet's weight equal to the one from its latest visit."""
        for pet in self.pet_id:
            latest = self.search([('pet_id', '=', pet.id), ('weight_kg', '>', 0)], limit=1)
            if latest and latest.weight_kg != pet.weight_kg:
                pet.weight_kg = latest.weight_kg

    # ---- APIs ----

    @api.model
    def open_visit(self, appointment_id):
        """API: everything the vet needs for one appointment, and the notes already saved."""
        self.check_access('read')
        appointment = self._get_consultation(appointment_id)
        visit, pet, start = appointment.visit_ids[:1], appointment.pet_id, to_clinic_time(appointment.start)
        products = self.env['product.product'].sudo().search([
            ('clinic_type', 'in', ('medicine', 'vaccine')), ('vaccine_species', 'in', (False, pet.species))],
            order='name')
        left = {stock['product_id']: stock['left'] for stock in self.env['sale.order']._get_stock(products)}
        bill = appointment.sudo().sale_order_id
        return {
            'appointment': {
                'id': appointment.id,
                'day': fields.Date.to_string(start.date()),
                'time': time_label(start),
                'vet': appointment.staff_id.sudo().name,
                'reason': appointment.reason,
                'state': appointment.state,
                'bill_id': bill.id,
            },
            'is_billed': bool(bill) and bill.bill_state not in ('draft', 'cancelled'),
            'can_write': self.has_access('create'),
            'card': pet.health_card(),
            'visit': {
                'id': visit.id,
                'symptoms': visit.symptoms,
                'diagnosis': visit.diagnosis,
                'notes': visit.notes,
                'weight_kg': visit.weight_kg,
                'medicines': [
                    {'product_id': line.product_id.id, 'dosage': line.dosage, 'quantity': line.quantity}
                    for line in visit.prescription_ids],
                'vaccine_ids': visit.vaccination_ids.product_id.ids,
            } if visit else False,
            'medicines': [
                {'id': product.id, 'name': product.name, 'left': left.get(product.id, 0)}
                for product in products if product.clinic_type == 'medicine'],
            'vaccines': [
                {**self._get_next_dose(pet, product, visit), 'left': left.get(product.id, 0)}
                for product in products if product.clinic_type == 'vaccine'],
        }

    @api.model
    def save_visit(self, appointment_id, values):
        """API: save the vet's notes, medicines and vaccines, and complete the appointment.

        Saving again replaces them. A bill that isn't confirmed yet is filled in again to match.
        """
        appointment = self._get_consultation(appointment_id)
        visit, bill = appointment.visit_ids[:1], appointment.sudo().sale_order_id
        if bill and bill.bill_state not in ('draft', 'cancelled'):
            raise UserError(self.env._(
                "This visit is already on a confirmed or part-paid bill, so it can't be changed."))
        vaccines = self.env['product.product'].browse(values.get('vaccine_ids') or [])
        given = visit.vaccination_ids
        vals = {
            'symptoms': values.get('symptoms'),
            'diagnosis': values.get('diagnosis'),
            'notes': values.get('notes'),
            'weight_kg': values.get('weight_kg') or 0,
            'prescription_ids': [Command.delete(line.id) for line in visit.prescription_ids] + [
                Command.create({
                    'product_id': line['product_id'], 'dosage': line['dosage'], 'quantity': line['quantity'],
                }) for line in values.get('medicines') or []],
            'vaccination_ids': [Command.delete(v.id) for v in given if v.product_id not in vaccines] + [
                Command.create({'product_id': vaccine.id}) for vaccine in vaccines - given.product_id],
        }
        if visit:
            visit.write(vals)
        else:
            self.create({'appointment_id': appointment.id, **vals})
        self.env.flush_all()
        if bill and bill.bill_state == 'draft':
            # sudo: vets can't open bills, but the front desk must see what the vet added
            self.env['sale.order'].sudo().create_bill(appointment_ids=appointment.ids, refresh=True)
        return self.open_visit(appointment.id)

    @api.model
    def _get_consultation(self, appointment_id):
        appointment = self.env['pashu.appointment'].browse(appointment_id).exists()
        if not appointment or appointment.kind != 'consultation':
            raise UserError(self.env._("Choose a consultation."))
        return appointment

    @api.model
    def _get_next_dose(self, pet, vaccine, visit):
        """Which dose of this vaccine today's would be, and when the one after it is due."""
        given = pet.vaccination_ids.filtered(lambda v: v.product_id == vaccine and not (visit and v.visit_id == visit))
        dose = max(given.mapped('dose_no'), default=0) + 1
        days = vaccine.series_gap_days if dose < vaccine.series_doses else vaccine.booster_days
        return {
            'id': vaccine.id,
            'name': vaccine.name,
            'dose': self.env._("Booster") if dose > vaccine.series_doses else self.env._(
                "Dose %(number)s of %(total)s", number=dose, total=vaccine.series_doses),
            'next_due_on': fields.Date.to_string(clinic_today() + timedelta(days=days)),
        }
