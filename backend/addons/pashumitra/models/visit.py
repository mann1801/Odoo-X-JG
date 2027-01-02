from odoo import api, fields, models
from odoo.exceptions import ValidationError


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
