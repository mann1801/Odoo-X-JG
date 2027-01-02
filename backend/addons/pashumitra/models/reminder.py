"""Reminders to pet parents: the day before an appointment, and from a week before a vaccine is due.

Parents with a login see them in the app on their own. For everyone else the front desk sends the message.
"""
from datetime import datetime, time, timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .common import clinic_today, phone_digits, time_label, to_clinic_time, to_utc

VACCINE_DAYS = 7


def day_label(day):
    """Sunday, 3 January"""
    return f'{day:%A}, {day.day} {day:%B}'


class Reminder(models.AbstractModel):
    _name = 'pashu.reminder'
    _description = 'Reminders to Pet Parents'

    @api.model
    def _get_appointments(self):
        """Tomorrow's booked appointments."""
        tomorrow = clinic_today() + timedelta(days=1)
        return self.env['pashu.appointment'].search([
            ('state', '=', 'booked'), ('start', '>=', to_utc(datetime.combine(tomorrow, time()))),
            ('start', '<', to_utc(datetime.combine(tomorrow + timedelta(days=1), time())))], order='start, id')

    @api.model
    def _get_vaccinations(self):
        """The last dose of each vaccine whose next one is due this week, or overdue."""
        return self.env['pashu.vaccination'].search([
            ('is_latest', '=', True), ('pet_id.active', '=', True),
            ('next_due_on', '<=', clinic_today() + timedelta(days=VACCINE_DAYS))], order='next_due_on, id')

    @api.model
    def _get_next_consultation(self, pet):
        return self.env['pashu.appointment'].search([
            ('pet_id', '=', pet.id), ('kind', '=', 'consultation'), ('state', '=', 'booked'),
            ('start', '>', fields.Datetime.now())], order='start', limit=1)

    @api.model
    def _get_vaccine_text(self, vaccination):
        """What to tell the parent, and the vet visit that is already booked, if any."""
        names = {'pet': vaccination.pet_id.name, 'vaccine': vaccination.product_id.name,
                 'day': day_label(vaccination.next_due_on)}
        if vaccination.next_due_on < clinic_today():
            text = self.env._("%(pet)s's %(vaccine)s was due on %(day)s.", **names)
        else:
            text = self.env._("%(pet)s's %(vaccine)s is due on %(day)s.", **names)
        visit = self._get_next_consultation(vaccination.pet_id)
        if visit:
            start = to_clinic_time(visit.start)
            text += " " + self.env._("Please ask for it at your visit on %(day)s, %(time)s.",
                                     day=day_label(start), time=time_label(start))
        return text, visit

    @api.model
    def _describe(self, kind, record, about, day, text, time=False):
        owner, digits = record.owner_id, phone_digits(record.owner_phone)
        reminded = record.reminded_at and to_clinic_time(record.reminded_at)
        return {
            'kind': kind,
            'id': record.id,
            'pet_id': record.pet_id.id,
            'pet': record.pet_id.name,
            'owner': owner.name,
            'phone': owner.phone,
            'whatsapp': f'91{digits}' if digits else False,
            'about': about,
            'day': fields.Date.to_string(day),
            'time': time,
            'is_overdue': day < clinic_today(),
            'message': self.env._("Hello %(owner)s, this is PashuMitra Pet Care. %(text)s", owner=owner.name, text=text),
            'reminded_on': fields.Date.to_string(reminded.date()) if reminded else False,
            'reminded_time': time_label(reminded) if reminded else False,
        }

    @api.model
    def _get_sudo(self):
        if not self.env.su and not self.env.user.has_group('pashumitra.group_front_desk'):
            raise AccessError(self.env._("Only the front desk can send reminders."))
        return self.sudo()

    @api.model
    def reminders(self):
        """API: everyone to remind now, with the message to send."""
        sudo, rows = self._get_sudo(), []
        for appointment in sudo._get_appointments():
            start = to_clinic_time(appointment.start)
            text = self.env._(
                "%(pet)s's appointment is tomorrow, %(day)s, at %(time)s: %(service)s with %(staff)s."
                " If you need another time, please tell us.",
                pet=appointment.pet_id.name, day=day_label(start), time=time_label(start),
                service=appointment.service_id.name, staff=appointment.staff_id.name)
            rows.append(sudo._describe(
                'appointment', appointment, appointment.service_id.name, start.date(), text, time_label(start)))
        for vaccination in sudo._get_vaccinations():
            text, visit = sudo._get_vaccine_text(vaccination)
            if not visit:
                text += " " + self.env._("Please call us to book a visit.")
            rows.append(sudo._describe(
                'vaccine', vaccination, vaccination.product_id.name, vaccination.next_due_on, text))
        return rows

    @api.model
    def mark(self, kind, record_id, is_reminded=True):
        """API: note that the parent was reminded, or undo it. Returns the new list."""
        sudo = self._get_sudo()
        records = sudo._get_appointments() if kind == 'appointment' else sudo._get_vaccinations()
        record = records.filtered(lambda r: r.id == record_id)
        if not record:
            raise UserError(self.env._("This reminder isn't needed any more. Refresh the page."))
        record.reminded_at = fields.Datetime.now() if is_reminded else False
        return self.reminders()

    @api.model
    def _get_for_family(self, family):
        """What a pet parent sees at the top of their own screen."""
        today, rows = clinic_today(), []
        appointments = self.env['pashu.appointment'].search([
            ('pet_id', 'in', family.ids), ('state', '=', 'booked'), ('start', '>', fields.Datetime.now()),
            ('start', '<', to_utc(datetime.combine(today + timedelta(days=2), time())))], order='start')
        for appointment in appointments:
            start = to_clinic_time(appointment.start)
            rows.append({
                'id': f'appointment {appointment.id}', 'pet_id': appointment.pet_id.id, 'can_book': False,
                'text': self.env._(
                    "%(day)s at %(time)s: %(service)s for %(pet)s with %(staff)s.",
                    day=self.env._("Today") if start.date() == today else self.env._("Tomorrow"),
                    time=time_label(start), service=appointment.service_id.name, pet=appointment.pet_id.name,
                    staff=appointment.staff_id.name)})
        for vaccination in self._get_vaccinations().filtered(lambda v: v.pet_id in family):
            text, visit = self._get_vaccine_text(vaccination)
            rows.append({
                'id': f'vaccine {vaccination.id}', 'pet_id': vaccination.pet_id.id, 'can_book': not visit, 'text': text})
        return rows
