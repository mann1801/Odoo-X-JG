import base64
import binascii

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.binary import BinaryBytes
from odoo.tools.mimetypes import guess_mimetype

from .common import SPECIES, TEMPERAMENTS, clinic_today, time_label, to_clinic_time

PHOTO_TYPES = {'image/jpeg', 'image/png', 'image/webp'}
MAX_FILE_MB = 10


class Pet(models.Model):
    _name = 'pashu.pet'
    _description = 'Pet'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'image.mixin']
    _order = 'name, id'

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    owner_id = fields.Many2one('res.partner', required=True, index=True, ondelete='restrict', tracking=True)
    owner_phone = fields.Char(related='owner_id.phone')
    species = fields.Selection(SPECIES, required=True, default='dog')
    breed = fields.Char()
    birth_date = fields.Date()
    age = fields.Char(compute='_compute_age')
    weight_kg = fields.Float('Weight (kg)', digits=(5, 2), tracking=True, help="Updated from the latest vet visit.")
    allergies = fields.Char(tracking=True)
    temperament = fields.Selection(TEMPERAMENTS, required=True, default='calm', tracking=True)
    usual_vet_id = fields.Many2one(
        'hr.employee', index='btree_not_null', ondelete='set null', domain="[('clinic_role', '=', 'vet')]")
    wellness_start = fields.Date('Wellness Plan From')
    wellness_end = fields.Date('Wellness Plan Until')
    has_wellness_plan = fields.Boolean(compute='_compute_has_wellness_plan')

    appointment_ids = fields.One2many('pashu.appointment', 'pet_id')
    visit_ids = fields.One2many('pashu.visit', 'pet_id')
    vaccination_ids = fields.One2many('pashu.vaccination', 'pet_id')
    boarding_ids = fields.One2many('pashu.boarding', 'pet_id')
    appointment_count = fields.Integer(compute='_compute_counts')
    visit_count = fields.Integer(compute='_compute_counts')
    boarding_count = fields.Integer(compute='_compute_counts')

    _weight_positive = models.Constraint('CHECK (weight_kg >= 0)', "Weight can't be negative.")
    _wellness_dates = models.Constraint(
        'CHECK (wellness_start IS NULL OR wellness_end IS NULL OR wellness_end > wellness_start)',
        "The Wellness Plan must end after it starts.",
    )

    @api.depends('birth_date')
    def _compute_age(self):
        today = clinic_today()
        for pet in self:
            if not pet.birth_date:
                pet.age = False
                continue
            age = relativedelta(today, pet.birth_date)
            months = age.years * 12 + age.months
            if age.years > 1:
                pet.age = self.env._("%s years", age.years)
            else:
                pet.age = self.env._("1 month") if months == 1 else self.env._("%s months", months)

    @api.depends('wellness_start', 'wellness_end')
    def _compute_has_wellness_plan(self):
        today = clinic_today()
        for pet in self:
            pet.has_wellness_plan = bool(
                pet.wellness_start and pet.wellness_end and pet.wellness_start <= today <= pet.wellness_end)

    @api.depends('appointment_ids', 'visit_ids', 'boarding_ids')
    def _compute_counts(self):
        for pet in self:
            pet.appointment_count = len(pet.appointment_ids)
            pet.visit_count = len(pet.visit_ids)
            pet.boarding_count = len(pet.boarding_ids)

    @api.constrains('birth_date')
    def _check_birth_date(self):
        today = clinic_today()
        for pet in self:
            if pet.birth_date and pet.birth_date > today:
                raise ValidationError(self.env._("%s can't be born in the future.", pet.name))

    def _open_related(self, model, name, views):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': name,
            'res_model': model,
            'view_mode': views,
            'domain': [('pet_id', '=', self.id)],
            'context': {'default_pet_id': self.id},
        }

    def action_view_appointments(self):
        return self._open_related('pashu.appointment', self.env._("Appointments"), 'list,form')

    def action_view_visits(self):
        return self._open_related('pashu.visit', self.env._("Vet Visits"), 'list,form')

    def action_view_boardings(self):
        return self._open_related('pashu.boarding', self.env._("Boarding Stays"), 'list,form')

    # ---- APIs ----

    def _has_plan_on(self, day):
        """Did this pet have a Wellness Plan on that day?"""
        self.ensure_one()
        return bool(self.wellness_start and self.wellness_end and self.wellness_start <= day <= self.wellness_end)

    def _get_photo_url(self):
        self.ensure_one()
        if not self.image_128:
            return False
        # The address changes with the pet, so browsers never show an old photo
        return f'/web/image/pashu.pet/{self.id}/image_512?unique={int(self.write_date.timestamp())}'

    def _read_upload(self, data, types, problem):
        """Decode a file from React. Odoo looks inside the file, so a wrong name can't hide its real type."""
        self.ensure_one()
        self.check_access('write')
        try:
            content = base64.b64decode(data, validate=True)
        except (TypeError, ValueError, binascii.Error):
            content = b''
        if len(content) > MAX_FILE_MB * 1024 * 1024:
            raise UserError(self.env._("This file is too big. The limit is %s MB.", MAX_FILE_MB))
        if guess_mimetype(content) not in types:
            raise UserError(problem)
        return content

    def save_photo(self, data):
        """API: add or change the pet's photo. Returns its new address."""
        content = self._read_upload(data, PHOTO_TYPES, self.env._("Choose a JPG, PNG or WebP photo."))
        self.image_1920 = BinaryBytes(content)
        self.flush_recordset()
        return self._get_photo_url()

    def _get_certificates(self):
        return self.env['ir.attachment'].sudo().search([
            ('res_model', '=', self._name), ('res_id', '=', self.id), ('res_field', '=', False)])

    def add_certificate(self, name, data):
        """API: keep a vaccination certificate, as a PDF or a photo. The pet parent sees it on the health card."""
        content = self._read_upload(
            data, PHOTO_TYPES | {'application/pdf'}, self.env._("Choose a PDF, or a JPG, PNG or WebP photo."))
        if any(file.raw.content == content for file in self._get_certificates()):
            raise UserError(self.env._("%s already has this file.", self.name))
        name = str(name or '').strip()[-100:] or self.env._("Certificate")
        return self.env['ir.attachment'].sudo().create({
            'name': name, 'raw': content, 'res_model': self._name, 'res_id': self.id}).id

    def remove_certificate(self, file_id):
        """API: delete a certificate, for example one added to the wrong pet."""
        self.ensure_one()
        self.check_access('write')
        file = self._get_certificates().filtered(lambda f: f.id == file_id)
        if not file:
            raise UserError(self.env._("This file was already removed."))
        return file.unlink()

    def health_card(self):
        """API: everything about one pet on one page. For any staff member, and for the pet's own parent."""
        self.ensure_one()
        self.check_access('read')
        pet = self.sudo()  # groomers and caretakers can't open vet visits, but they can see the card
        is_parent = self.env.user._is_portal()
        to_string = fields.Date.to_string
        vaccines = self.env['product.product'].sudo().search([
            ('clinic_type', '=', 'vaccine'), ('vaccine_species', 'in', (False, pet.species))])
        latest = pet.vaccination_ids.filtered('is_latest').sorted('next_due_on')
        upcoming = pet.appointment_ids.filtered(
            lambda a: a.state == 'booked' and a.start >= fields.Datetime.now()).sorted('start')[:1]
        due = latest.filtered('next_due_on')[:1]

        def dose(vaccination, number):
            total = vaccination.product_id.series_doses
            if number > total:
                return self.env._("Booster")
            return self.env._("Dose %(number)s of %(total)s", number=number, total=total)

        def get_file_url(file):
            url = f'/web/content/{file.id}?download=true'
            # Odoo opens a file for a pet parent only with the file's own secret
            return f'{url}&access_token={file.generate_access_token()[0]}' if is_parent else url

        return {
            'id': pet.id,
            'name': pet.name,
            'photo_url': pet._get_photo_url(),
            'species': pet.species,
            'breed': pet.breed,
            'age': pet.age,
            'birth_date': to_string(pet.birth_date) if pet.birth_date else False,
            'weight_kg': pet.weight_kg,
            'allergies': pet.allergies,
            'temperament': pet.temperament,
            'owner': {
                'id': pet.owner_id.id, 'name': pet.owner_id.name, 'phone': pet.owner_id.phone,
                'has_login': bool(pet.owner_id.user_ids),
            },
            'usual_vet': pet.usual_vet_id.name,
            'wellness_plan_until': to_string(pet.wellness_end) if pet.has_wellness_plan else False,
            'next_vaccine': {
                'vaccine': due.product_id.name,
                'dose': dose(due, due.dose_no + 1),
                'due_on': to_string(due.next_due_on),
                'status': due.due_status,
            } if due else False,
            'next_appointment': {
                'id': upcoming.id,
                'service': upcoming.service_id.name,
                'staff': upcoming.staff_id.name,
                'day': to_string(to_clinic_time(upcoming.start).date()),
                'time': time_label(to_clinic_time(upcoming.start)),
            } if upcoming else False,
            'vaccines': [{
                'id': v.id,
                'vaccine': v.product_id.name,
                'dose': dose(v, v.dose_no),
                'given_on': to_string(v.given_on),
                'next_due_on': to_string(v.next_due_on) if v.next_due_on else False,
                'status': v.due_status if v.is_latest else 'done',
            } for v in pet.vaccination_ids.sorted('given_on', reverse=True)],
            'vaccines_not_given': (vaccines - pet.vaccination_ids.product_id).mapped('name'),
            'visits': [{
                'id': visit.id,
                'day': to_string(to_clinic_time(visit.visited_at).date()),
                'vet': visit.vet_id.name,
                'symptoms': visit.symptoms,
                'diagnosis': visit.diagnosis,
                'notes': False if is_parent else visit.notes,  # the vet's own notes
                'weight_kg': visit.weight_kg,
                'medicines': [{
                    'name': line.product_id.name, 'dosage': line.dosage, 'quantity': line.quantity,
                } for line in visit.prescription_ids],
            } for visit in pet.visit_ids],
            'stays': [{
                'id': stay.id,
                'kennel': stay.kennel_id.name,
                'check_in': to_string(stay.check_in),
                'check_out': to_string(stay.check_out),
                'state': stay.state,
            } for stay in pet.boarding_ids if stay.state != 'cancelled'],
            'documents': [{
                'id': file.id, 'name': file.name, 'url': get_file_url(file),
            } for file in self._get_certificates()],
        }
