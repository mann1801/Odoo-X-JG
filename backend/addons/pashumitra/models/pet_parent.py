"""What a pet parent can do with their own login. They are Odoo portal users, linked to the pets' owner.

Parents have no access to the clinic's tables, except to read their own pets. Every method here starts
from the logged-in parent's family, so another family's pets and bookings can't be reached.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .common import time_label, to_clinic_time


class PetParent(models.AbstractModel):
    _name = 'pashu.parent'
    _description = 'Pet Parent Screens'

    @api.model
    def _get_family(self):
        user = self.env.user
        if not user._is_portal():
            raise AccessError(self.env._("Only a pet parent can use this."))
        return self.env['pashu.pet'].sudo().search([('owner_id', '=', user.partner_id.id)])

    @api.model
    def _get_pet(self, pet_id):
        pet = self._get_family().filtered(lambda p: p.id == pet_id)
        if not pet:
            raise AccessError(self.env._("This pet isn't in your family."))
        return pet

    @api.model
    def _can_move(self, appointment):
        return appointment.state == 'booked' and appointment.start > fields.Datetime.now()

    @api.model
    def _describe(self, appointment):
        start = to_clinic_time(appointment.start)
        return {
            'id': appointment.id,
            'pet_id': appointment.pet_id.id,
            'pet': appointment.pet_id.name,
            'service_id': appointment.service_id.id,
            'service': appointment.service_id.name,
            'staff': appointment.staff_id.name,
            'day': fields.Date.to_string(start.date()),
            'time': time_label(start),
            'state': appointment.state,
            'can_move': self._can_move(appointment),
        }

    @api.model
    def home(self):
        """API: the parent's reminders, pets, coming appointments and the services they can book."""
        family = self._get_family()
        appointments = self.env['pashu.appointment'].sudo().search([
            ('pet_id', 'in', family.ids), ('state', 'in', ('booked', 'checked_in')),
            ('stop', '>', fields.Datetime.now())], order='start')
        services = self.env['product.product'].sudo().search([
            ('clinic_type', 'in', ('consultation', 'grooming'))], order='clinic_type, name')
        pets = []
        for pet in family:
            due = pet.vaccination_ids.filtered(lambda v: v.is_latest and v.next_due_on).sorted('next_due_on')[:1]
            pets.append({
                'id': pet.id,
                'name': pet.name,
                'photo_url': pet._get_photo_url(),
                'species': pet.species,
                'breed': pet.breed,
                'age': pet.age,
                'next_vaccine': {
                    'vaccine': due.product_id.name,
                    'due_on': fields.Date.to_string(due.next_due_on),
                    'status': due.due_status,
                } if due else False,
            })
        return {
            'name': self.env.user.name,
            'reminders': self.env['pashu.reminder'].sudo()._get_for_family(family),
            'pets': pets,
            'appointments': [self._describe(appointment) for appointment in appointments],
            'services': [{'id': s.id, 'name': s.name, 'minutes': s.duration_min} for s in services],
        }

    @api.model
    def _get_free_staff(self, pet, service_id, day):
        """The same free times the front desk sees, without the other families' bookings."""
        schedule = self.env['pashu.appointment'].sudo().free_slots(service_id, day, pet.id)
        return [person for person in schedule['staff'] if person['slots']]

    @api.model
    def free_times(self, pet_id, service_id, day):
        """API: when each vet or groomer is free for this pet."""
        return {'day': day, 'staff': [{
            'id': person['id'],
            'name': person['name'],
            'slots': [{'start': slot['start'], 'time': slot['time']} for slot in person['slots']],
        } for person in self._get_free_staff(self._get_pet(pet_id), service_id, day)]}

    @api.model
    def _get_slot(self, pet, service_id, start, staff_id):
        """Check that this time is still free, and choose the room."""
        day = to_clinic_time(fields.Datetime.to_datetime(start)).date()
        for person in self._get_free_staff(pet, service_id, day):
            for slot in person['slots']:
                if person['id'] == staff_id and slot['start'] == start:
                    return {'start': start, 'staff_id': staff_id, 'room_id': slot['room_id']}
        raise UserError(self.env._("This time was just taken. Please choose another one."))

    @api.model
    def book(self, pet_id, service_id, start, staff_id, reason=None):
        """API: book a free time for one of the parent's pets."""
        pet = self._get_pet(pet_id)
        slot = self._get_slot(pet, service_id, start, staff_id)
        return self._describe(self.env['pashu.appointment'].sudo().create({
            **slot, 'pet_id': pet.id, 'service_id': service_id, 'reason': (reason or '').strip()[:200] or False}))

    @api.model
    def move(self, appointment_id, start, staff_id):
        """API: move one of the family's appointments to another free time."""
        appointment = self.env['pashu.appointment'].sudo().search([
            ('id', '=', appointment_id), ('pet_id', 'in', self._get_family().ids)])
        if not appointment:
            raise AccessError(self.env._("This appointment isn't for your family."))
        if not self._can_move(appointment):
            raise UserError(self.env._("This appointment can't be moved any more. Please call the clinic."))
        appointment.write(self._get_slot(appointment.pet_id, appointment.service_id.id, start, staff_id))
        return self._describe(appointment)
