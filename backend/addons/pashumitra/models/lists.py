"""Pages and search for the long lists. PostgreSQL does the work, so the oldest rows can be found too."""
import re

from odoo import api, fields, models
from odoo.fields import Domain
from odoo.tools import SQL

from .common import time_label, to_clinic_time

PAGE_SIZE = 10
PHONE = re.compile(r'[+0-9\s()./-]+')  # anything else in the search box is a name


def get_page(total, page):
    """The page to show and its first row. Asking for a page after the last one gives the last one."""
    pages = max(1, -(-total // PAGE_SIZE))
    number = min(max(int(page or 1), 1), pages)
    return {'total': total, 'page': number, 'pages': pages, 'size': PAGE_SIZE}, (number - 1) * PAGE_SIZE


def find_phone(model, text):
    """Records whose phone number has these digits, however it was typed: +91 98765 43210, 098765-43210 or 43210."""
    digits = re.sub(r'[^0-9]', '', text)[-10:]
    if not digits:
        return []
    model.flush_model(['phone'])
    rows = model.env.execute_query(SQL(
        "SELECT id FROM %s WHERE regexp_replace(phone, '[^0-9]', '', 'g') LIKE %s",
        SQL.identifier(model._table), f'%{digits}%'))
    return [row[0] for row in rows]


def clean(search):
    return search.strip()[:60] if isinstance(search, str) else ''


def pet_domain(env, text, path=''):
    """Search by phone number, or by the name of the pet or its owner. `path` leads from the record to the pet."""
    if not text:
        return Domain.TRUE
    if PHONE.fullmatch(text):
        return Domain(f'{path}owner_id', 'in', find_phone(env['res.partner'], text))
    return Domain(f'{path}name', 'ilike', text) | Domain(f'{path}owner_id.name', 'ilike', text)


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    @api.model
    def find_enquiries(self, search='', status='all', page=1, by_day=False):
        """API: one page of enquiries, as in `get_enquiry`, and how many have each status.

        `by_day` puts the latest booking first instead of the latest enquiry, for the Bookings screen.
        """
        self.check_access('read')
        Lead = self.with_context(active_test=False)
        text, found = clean(search), Domain('enquiry_source', '!=', False)
        if text:
            match = pet_domain(self.env, text, 'pet_id.')
            if PHONE.fullmatch(text):
                match |= Domain('id', 'in', find_phone(Lead, text))
            else:
                match |= Domain('contact_name', 'ilike', text) | Domain('pet_name', 'ilike', text)
            found &= match
        booked = Lead._get_booked_domain()
        domains = {
            'all': found,
            'new': found & ~booked & Domain('active', '=', True),
            'booked': found & booked,
            'lost': found & ~booked & Domain('active', '=', False),
        }
        status = status if status in domains else 'all'
        counts = {name: Lead.search_count(domain) for name, domain in domains.items()}
        info, offset = get_page(counts[status], page)
        if by_day:
            leads = Lead.search(domains[status])
            days = leads._get_booking_days()
            leads = leads.sorted(lambda lead: (days.get(lead.id, ''), lead.id), reverse=True)[offset:offset + PAGE_SIZE]
        else:
            leads = Lead.search(
                domains[status], order='create_date desc, id desc', offset=offset, limit=PAGE_SIZE)
        return {**info, 'counts': counts, 'rows': [lead._get_enquiry() for lead in leads]}

    @api.model
    def _get_booked_domain(self):
        """The same rule as `_get_booking`, for the database."""
        return (
            Domain('clinic_appointment_ids', 'any!', Domain('state', 'not in', ('cancelled', 'no_show')))
            | Domain('clinic_stay_ids', 'any!', Domain('state', '!=', 'cancelled'))
            | (Domain('clinic_service_id', 'any!', Domain('clinic_type', 'in', ('wellness_plan', 'puppy_pack')))
               & Domain('order_ids', 'any!', Domain('state', '!=', 'cancel'))))

    def _get_booking_days(self):
        """{enquiry id: day of its booking}, for many enquiries at once."""
        days, mine = {}, Domain('lead_id', 'in', self.ids)
        for appointment in self.env['pashu.appointment'].sudo().search(
                mine & Domain('state', 'not in', ('cancelled', 'no_show'))):
            days.setdefault(appointment.lead_id.id, fields.Date.to_string(to_clinic_time(appointment.start).date()))
        for stay in self.env['pashu.boarding'].sudo().search(mine & Domain('state', '!=', 'cancelled')):
            days.setdefault(stay.lead_id.id, fields.Date.to_string(stay.check_in))
        for bill in self.env['sale.order'].sudo().search(
                [('opportunity_id', 'in', self.ids), ('state', '!=', 'cancel')]):
            days.setdefault(bill.opportunity_id.id, fields.Date.to_string(to_clinic_time(bill.date_order).date()))
        return days


class Appointment(models.Model):
    _inherit = 'pashu.appointment'

    @api.model
    def find_appointments(self, search, page=1):
        """API: appointments on any day, by phone number, pet or owner. The latest day is first."""
        self.check_access('read')
        text, Found = clean(search), self.sudo()
        domain = Domain('state', 'not in', ('cancelled', 'no_show')) & (
            pet_domain(Found.env, text, 'pet_id.') if text else Domain.FALSE)
        info, offset = get_page(Found.search_count(domain), page)
        rows = []
        for appointment in Found.search(domain, order='start desc, id desc', offset=offset, limit=PAGE_SIZE):
            start = to_clinic_time(appointment.start)
            rows.append({
                'id': appointment.id, 'day': fields.Date.to_string(start.date()), 'time': time_label(start),
                'pet': appointment.pet_id.name, 'owner': appointment.owner_id.name, 'phone': appointment.owner_phone,
                'service': appointment.service_id.name, 'staff': appointment.staff_id.name,
                'state': appointment.state, 'is_emergency': appointment.is_emergency})
        return {**info, 'rows': rows}


class Pet(models.Model):
    _inherit = 'pashu.pet'

    @api.model
    def find_pets(self, search='', page=1):
        """API: one page of pets, by phone number, pet, owner or breed."""
        text = clean(search)
        domain = pet_domain(self.env, text)
        if text and not PHONE.fullmatch(text):
            domain |= Domain('breed', 'ilike', text)
        info, offset = get_page(self.search_count(domain), page)
        pets = self.search(domain, order='name, id', offset=offset, limit=PAGE_SIZE)
        return {**info, 'rows': [{
            'id': pet.id, 'name': pet.name, 'breed': pet.breed, 'species': pet.species,
            'owner': pet.owner_id.name, 'phone': pet.owner_phone} for pet in pets]}
