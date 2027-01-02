from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .common import clinic_today


class Vaccination(models.Model):
    _name = 'pashu.vaccination'
    _description = 'Vaccination'
    _order = 'given_on desc, id desc'

    pet_id = fields.Many2one(
        'pashu.pet', required=True, index=True, ondelete='restrict',
        compute='_compute_pet_id', store=True, readonly=False, precompute=True)
    owner_id = fields.Many2one(related='pet_id.owner_id')
    owner_phone = fields.Char(related='pet_id.owner_id.phone')
    visit_id = fields.Many2one('pashu.visit', index='btree_not_null', ondelete='cascade')
    product_id = fields.Many2one(
        'product.product', 'Vaccine', required=True, index=True, ondelete='restrict',
        domain="[('clinic_type', '=', 'vaccine')]")
    given_on = fields.Date(required=True, default=lambda self: clinic_today())
    dose_no = fields.Integer('Dose', compute='_compute_dose_no', store=True, readonly=False)
    next_due_on = fields.Date('Next Due', compute='_compute_next_due_on', store=True, readonly=False, index=True)
    is_latest = fields.Boolean(
        compute='_compute_is_latest', store=True, help="The pet's most recent dose of this vaccine.")
    reminded_at = fields.Datetime(
        'Reminded', copy=False, help="When the front desk reminded the pet parent about the next dose.")
    due_status = fields.Selection(
        [('ok', 'Up to Date'), ('due_soon', 'Due This Week'), ('overdue', 'Overdue')], compute='_compute_due_status')

    _once_a_day = models.Constraint(
        'UNIQUE (pet_id, product_id, given_on)', "This pet already had this vaccine on that day.")
    _due_after_given = models.Constraint(
        'CHECK (next_due_on IS NULL OR next_due_on > given_on)', "The next dose must be after this one.")

    @api.depends('visit_id')
    def _compute_pet_id(self):
        for vaccination in self:
            vaccination.pet_id = vaccination.visit_id.pet_id or vaccination.pet_id

    @api.depends('pet_id', 'product_id', 'given_on')
    def _compute_dose_no(self):
        for vaccination in self:
            earlier = self.search([
                ('pet_id', '=', vaccination.pet_id.id),
                ('product_id', '=', vaccination.product_id.id),
                ('given_on', '<', vaccination.given_on),
            ]) if vaccination.given_on else self
            vaccination.dose_no = max(earlier.mapped('dose_no'), default=0) + 1

    @api.depends('dose_no', 'product_id', 'given_on')
    def _compute_next_due_on(self):
        for vaccination in self:
            vaccine = vaccination.product_id
            if not vaccine or not vaccination.given_on:
                vaccination.next_due_on = False
                continue
            in_first_course = vaccination.dose_no < vaccine.series_doses
            days = vaccine.series_gap_days if in_first_course else vaccine.booster_days
            vaccination.next_due_on = vaccination.given_on + timedelta(days=days)

    @api.depends('pet_id.vaccination_ids.given_on', 'pet_id.vaccination_ids.product_id')
    def _compute_is_latest(self):
        for vaccination in self:
            vaccination.is_latest = not any(
                other.product_id == vaccination.product_id and other.given_on > vaccination.given_on
                for other in vaccination.pet_id.vaccination_ids if other.given_on and vaccination.given_on)

    @api.depends('next_due_on')
    def _compute_due_status(self):
        today = clinic_today()
        for vaccination in self:
            due = vaccination.next_due_on
            if due and due < today:
                vaccination.due_status = 'overdue'
            elif due and due <= today + timedelta(days=7):
                vaccination.due_status = 'due_soon'
            else:
                vaccination.due_status = 'ok'

    @api.depends('pet_id.name', 'product_id.name')
    def _compute_display_name(self):
        for vaccination in self:
            parts = [vaccination.pet_id.name, vaccination.product_id.name]
            vaccination.display_name = " - ".join(filter(None, parts)) or False

    @api.constrains('pet_id', 'visit_id', 'product_id', 'dose_no')
    def _check_vaccination(self):
        for vaccination in self:
            pet, vaccine = vaccination.pet_id, vaccination.product_id
            if vaccine.clinic_type != 'vaccine':
                raise ValidationError(self.env._("%s is not a vaccine.", vaccine.name))
            if vaccine.vaccine_species and vaccine.vaccine_species != pet.species:
                raise ValidationError(self.env._(
                    "%(vaccine)s is not for %(species)ss.", vaccine=vaccine.name, species=pet.species))
            if vaccination.visit_id and vaccination.visit_id.pet_id != pet:
                raise ValidationError(self.env._("This vet visit is for %s.", vaccination.visit_id.pet_id.name))
            if vaccination.dose_no < 1:
                raise ValidationError(self.env._("The dose number starts at 1."))
