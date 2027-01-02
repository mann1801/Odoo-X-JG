"""Emergency walk-ins: the soonest vet, even if a waiting booking has to move to later the same day."""
from datetime import datetime, time, timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .common import CLOSES_AT, OPENS_AT, phone_digits, time_label, to_clinic_time, to_utc

MINUTES_LEFT = 10  # the time slot that is running now still counts if this much of it is left


class Appointment(models.Model):
    _inherit = 'pashu.appointment'

    @api.model
    def _check_front_desk(self):
        if not self.env.user.has_group('pashumitra.group_front_desk'):
            raise AccessError(self.env._("Only the front desk can check in an emergency."))

    @api.model
    def emergency_options(self, pet_id=None):
        """API: every vet's soonest time today for an emergency, the quickest first.

        An option with a `move` takes the time of a booking that hasn't started, and shows its new time.
        """
        self._check_front_desk()
        pet = self.env['pashu.pet'].browse(pet_id or []).exists()
        service = self.env.ref('pashumitra.service_consultation').sudo()
        length = timedelta(minutes=service.duration_min)
        now = to_clinic_time(fields.Datetime.now()).replace(tzinfo=None)
        opens, closes = (datetime.combine(now.date(), time(hour)) for hour in (OPENS_AT, CLOSES_AT))
        starts, start = [], opens
        while start + length <= closes:
            if start + length >= now + timedelta(minutes=MINUTES_LEFT):
                starts.append(start)
            start += length

        busy = [
            (to_clinic_time(a.start).replace(tzinfo=None), to_clinic_time(a.stop).replace(tzinfo=None), a)
            for a in self._get_busy(opens, closes)]
        rooms = self.env['pashu.room'].search([('kind', '=', 'consultation')])
        vets = self.env['hr.employee'].sudo().search([('clinic_role', '=', 'vet')], order='name')
        leave = vets._get_leave_times(opens, closes)

        def find_room(vet, patient, start, stop, ignore=None):
            """A free room if this vet can see this patient then, or nothing."""
            overlapping = [a for a_start, a_stop, a in busy if a != ignore and a_start < stop and a_stop > start]
            if (any(a.staff_id == vet or (patient and a.pet_id == patient) for a in overlapping)
                    or any(l_start < stop and l_stop > start for l_start, l_stop in leave[vet.id])):
                return rooms.browse()
            return rooms.filtered(lambda room: room not in [a.room_id for a in overlapping])[:1]

        def describe(vet, room, start):
            return {
                'start': fields.Datetime.to_string(to_utc(start)), 'time': time_label(start), 'is_now': start <= now,
                'staff_id': vet.id, 'staff': vet.name, 'room_id': room.id, 'room': room.name}

        options = []
        for vet in vets:
            for start in starts:
                room = find_room(vet, pet, start, start + length)
                if room:
                    options.append({**describe(vet, room, start), 'move': False})
                    break
        soonest = min((option['start'] for option in options), default=None)

        def find_new_time(booking, stop):
            """The next free time today for a booking that makes room. Its own vet comes first."""
            for start in starts:
                for vet in booking.staff_id.sudo() | vets:
                    if start >= stop:
                        room = find_room(vet, booking.pet_id, start, start + (booking.stop - booking.start), booking)
                        if room and start + (booking.stop - booking.start) <= closes:
                            return describe(vet, room, start)

        for vet in vets:
            for start in starts:
                if soonest and fields.Datetime.to_string(to_utc(start)) >= soonest:
                    break  # someone is free by then, so nobody has to move
                booking = next((a for a_start, _stop, a in busy if a_start == start and a.staff_id == vet), None)
                if not booking or booking.state != 'booked' or booking.is_emergency or booking.pet_id == pet:
                    continue
                room = find_room(vet, pet, start, start + length, booking)
                new_time = room and find_new_time(booking, start + length)
                if new_time:
                    options.append({**describe(vet, room, start), 'move': {
                        'id': booking.id, 'pet': booking.pet_id.name, 'owner': booking.owner_id.name,
                        'phone': booking.owner_phone, 'from': time_label(start), **new_time}})
                    break
        return sorted(options, key=lambda option: (option['start'], bool(option['move']), option['staff']))

    @api.model
    def book_emergency(self, option, pet_id=None, new_pet=None, reason=None):
        """API: check in an emergency at one of the `emergency_options`, all or nothing.

        For a pet we don't know yet, `new_pet` has the `contact_name`, `phone`, `pet_name` and `pet_species`.
        Returns the appointment, and who to call if another booking moved.
        """
        self._check_front_desk()

        def key(row):
            move = row.get('move') or {}
            return row.get('start'), row.get('staff_id'), move.get('id'), move.get('start'), move.get('staff_id')
        # Work out the options again: someone may have booked in the meantime
        chosen = next((row for row in self.emergency_options(pet_id) if key(row) == key(option)), None)
        if not chosen:
            raise UserError(self.env._("The schedule just changed. Please choose again."))
        service, reason = self.env.ref('pashumitra.service_consultation'), (reason or '').strip()[:200] or False
        lead = self.env['crm.lead']
        if not pet_id:
            values = {name: (new_pet or {}).get(name) for name in ('contact_name', 'phone', 'pet_name', 'pet_species')}
            lead = lead.browse(lead.save_enquiry({
                **values, 'pet_temperament': 'calm', 'enquiry_source': 'walk_in', 'clinic_service_id': service.id,
                'notes': reason})['id'])
            pet_id = lead.convert()['pet_id']

        moved, move = self.browse(), chosen['move']
        if move:
            moved = self.browse(move['id'])
            moved.write({name: move[name] for name in ('start', 'staff_id', 'room_id')})
            self.env.flush_all()  # its old time must be free before the emergency takes it
        appointment = self.create({
            'pet_id': pet_id, 'service_id': service.id, 'start': chosen['start'], 'staff_id': chosen['staff_id'],
            'room_id': chosen['room_id'], 'is_emergency': True, 'reason': reason, 'lead_id': lead.id})
        appointment.action_check_in()
        self.env.flush_all()
        digits = phone_digits(moved.owner_phone)
        return {
            'id': appointment.id,
            'pet': appointment.pet_id.name,
            'time': chosen['time'],
            'staff': chosen['staff'],
            'room': chosen['room'],
            'moved': {
                **{name: move[name] for name in ('id', 'pet', 'owner', 'phone', 'time', 'staff')},
                'whatsapp': f'91{digits}' if digits else False,
                'message': self.env._(
                    "Hello %(owner)s, this is PashuMitra Pet Care. We are treating an emergency, so %(pet)s's appointment"
                    " today moved from %(old)s to %(new)s with %(staff)s. Sorry! If that doesn't suit you, please tell us.",
                    owner=move['owner'], pet=move['pet'], old=move['from'], new=move['time'], staff=move['staff']),
            } if move else False,
        }
