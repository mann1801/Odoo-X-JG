from datetime import datetime, time, timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .common import CLOSES_AT, OPENS_AT, clinic_today, time_label, to_clinic_time, to_utc

ROLE_FOR_SERVICE = {'consultation': 'vet', 'grooming': 'groomer'}


class Appointment(models.Model):
    _name = 'pashu.appointment'
    _description = 'Appointment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start desc, id desc'

    name = fields.Char('Reference', default='New', readonly=True, copy=False)
    pet_id = fields.Many2one('pashu.pet', required=True, index=True, ondelete='restrict', tracking=True)
    owner_id = fields.Many2one(related='pet_id.owner_id')
    owner_phone = fields.Char(related='pet_id.owner_id.phone')
    temperament = fields.Selection(related='pet_id.temperament')
    service_id = fields.Many2one(
        'product.product', required=True, index=True, ondelete='restrict', tracking=True,
        domain="[('clinic_type', 'in', ['consultation', 'grooming'])]")
    kind = fields.Selection(related='service_id.clinic_type', string='Service Type', store=True, precompute=True)
    staff_id = fields.Many2one(
        'hr.employee', 'Vet or Groomer', required=True, index=True, ondelete='restrict', tracking=True,
        domain="[('clinic_role', '=', 'vet' if kind == 'consultation' else 'groomer')]")
    room_id = fields.Many2one(
        'pashu.room', required=True, index=True, ondelete='restrict', domain="[('kind', '=', kind)]")
    start = fields.Datetime(required=True, index=True, tracking=True)
    stop = fields.Datetime('End', compute='_compute_stop', store=True, precompute=True)
    state = fields.Selection([
        ('booked', 'Booked'),
        ('checked_in', 'Checked In'),
        ('completed', 'Completed'),
        ('no_show', 'No Show'),
        ('cancelled', 'Cancelled'),
    ], 'Status', required=True, default='booked', index=True, tracking=True, copy=False)
    is_emergency = fields.Boolean('Emergency')
    reason = fields.Char()
    lead_id = fields.Many2one('crm.lead', 'Enquiry', index='btree_not_null', ondelete='set null', copy=False)
    sale_order_id = fields.Many2one(
        'sale.order', 'Bill', index='btree_not_null', ondelete='set null', copy=False, readonly=True)
    visit_ids = fields.One2many('pashu.visit', 'appointment_id')
    reminded_at = fields.Datetime(
        'Reminded', compute='_compute_reminded_at', store=True, readonly=False, copy=False,
        help="When the front desk reminded the pet parent.")

    # PostgreSQL itself refuses overlaps, even if two people book at the same moment.
    _staff_busy = models.Constraint(
        "EXCLUDE USING gist (staff_id WITH =, tsrange(start, stop) WITH &&)"
        " WHERE (state NOT IN ('cancelled', 'no_show'))",
        "This vet or groomer is already booked at that time.",
    )
    _pet_busy = models.Constraint(
        "EXCLUDE USING gist (pet_id WITH =, tsrange(start, stop) WITH &&)"
        " WHERE (state NOT IN ('cancelled', 'no_show'))",
        "This pet already has an appointment at that time.",
    )
    # Groomers share the grooming bay, so only consultation rooms take one pet at a time.
    _room_busy = models.Constraint(
        "EXCLUDE USING gist (room_id WITH =, tsrange(start, stop) WITH &&)"
        " WHERE (state NOT IN ('cancelled', 'no_show') AND kind = 'consultation')",
        "This room is already booked at that time.",
    )

    def _auto_init(self):
        # The "no overlap" rules above need this PostgreSQL extension.
        self.env.cr.execute('CREATE EXTENSION IF NOT EXISTS btree_gist')
        return super()._auto_init()

    @api.depends('start', 'service_id.duration_min')
    def _compute_stop(self):
        for appointment in self:
            appointment.stop = appointment.start and (
                appointment.start + timedelta(minutes=appointment.service_id.duration_min))

    @api.depends('start')
    def _compute_reminded_at(self):
        """After a move, the pet parent needs a new reminder."""
        self.reminded_at = False

    @api.depends('pet_id.name', 'service_id.name')
    def _compute_display_name(self):
        for appointment in self:
            parts = [appointment.pet_id.name, appointment.service_id.name]
            appointment.display_name = " - ".join(filter(None, parts)) or appointment.name

    @api.onchange('service_id')
    def _onchange_service_id(self):
        """Clear a person or room that can't do the new service."""
        if self.room_id.kind != self.kind:
            self.room_id = False
        if self.staff_id.sudo().clinic_role != ROLE_FOR_SERVICE.get(self.kind):
            self.staff_id = False

    @api.constrains('service_id', 'staff_id', 'room_id', 'pet_id')
    def _check_who_and_where(self):
        for appointment in self:
            service, pet = appointment.service_id, appointment.pet_id
            staff = appointment.staff_id.sudo()  # not everyone who books can read HR records
            if service.clinic_type not in ROLE_FOR_SERVICE:
                raise ValidationError(self.env._("%s is not booked by time slot.", service.name))
            if staff.clinic_role != ROLE_FOR_SERVICE[service.clinic_type]:
                raise ValidationError(self.env._(
                    "%(staff)s can't do this service: %(service)s.", staff=staff.name, service=service.name))
            if appointment.room_id.kind != service.clinic_type:
                raise ValidationError(self.env._(
                    "%(room)s can't be used for this service: %(service)s.",
                    room=appointment.room_id.name, service=service.name))
            if service.clinic_type == 'grooming' and pet.temperament != 'calm' and not staff.is_senior:
                raise ValidationError(self.env._(
                    "%(pet)s is %(temperament)s, so only a senior groomer can take this booking.",
                    pet=pet.name, temperament=pet.temperament))

    @api.constrains('start', 'service_id')
    def _check_opening_hours(self):
        for appointment in self:
            start, stop = to_clinic_time(appointment.start), to_clinic_time(appointment.stop)
            closing = start.replace(hour=CLOSES_AT, minute=0, second=0, microsecond=0)
            if start.hour < OPENS_AT or stop > closing:
                raise ValidationError(self.env._("Choose a time between 9 AM and 8 PM."))

    @api.constrains('staff_id', 'start', 'service_id')
    def _check_staff_leave(self):
        for appointment in self.filtered(lambda a: a.state not in ('cancelled', 'no_show')):
            if appointment.staff_id.sudo()._is_on_leave(appointment.start, appointment.stop):
                raise ValidationError(self.env._(
                    "%s is on leave at that time.", appointment.staff_id.sudo().name))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('pashu.appointment') or 'New'
        return super().create(vals_list)

    def _move_to(self, state, allowed_from):
        for appointment in self:
            if appointment.state not in allowed_from:
                raise UserError(self.env._(
                    "%(appointment)s can't be changed because it is %(state)s.",
                    appointment=appointment.display_name,
                    state=dict(self._fields['state']._description_selection(self.env))[appointment.state].lower()))
        self.write({'state': state})
        self.flush_recordset(['state'])  # so a cancelled slot is free straight away

    def action_check_in(self):
        self._move_to('checked_in', ('booked',))

    def action_complete(self):
        self._move_to('completed', ('booked', 'checked_in'))

    def action_no_show(self):
        self._move_to('no_show', ('booked',))

    def action_cancel(self):
        self._move_to('cancelled', ('booked', 'checked_in'))

    def action_rebook(self):
        self._move_to('booked', ('cancelled', 'no_show'))
        self._check_staff_leave()

    def action_open_visit(self):
        """Open this appointment's vet visit, or a new one with the pet and vet filled in."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Vet Visit"),
            'res_model': 'pashu.visit',
            'view_mode': 'form',
            'res_id': self.visit_ids[:1].id,
            'context': {'default_appointment_id': self.id},
        }

    def action_bill(self):
        """Open the bill, creating it the first time."""
        bill = self.env['sale.order'].create_bill(appointment_ids=self.ids)
        return self.env['sale.order'].browse(bill['id'])._action_open_bill()

    # ---- APIs ----

    @api.model
    def _get_busy(self, start, stop):
        """Appointments that overlap these two clinic times."""
        return self.sudo().search([
            ('state', 'not in', ('cancelled', 'no_show')),
            ('start', '<', to_utc(stop)),
            ('stop', '>', to_utc(start)),
        ], order='start')

    @api.model
    def _why_not(self, person, service, pet, temperament=None):
        """Why this person can't do this service for this pet, or False if they can."""
        if person.clinic_role != ROLE_FOR_SERVICE[service.clinic_type]:
            return self.env._("Doesn't do this service")
        temperament = pet.temperament or temperament or 'calm'
        if service.clinic_type == 'grooming' and temperament != 'calm' and not person.is_senior:
            return self.env._("Only a senior groomer can take %s", pet.name or self.env._("this pet"))
        return False

    @api.model
    def free_slots(self, service_id, day, pet_id=None, temperament=None):
        """API: one day's schedule, with every time this pet can be booked for this service.

        Each free time has the room already chosen, so it can be passed straight to `create`.
        Pass `temperament` when the pet is still only an enquiry.
        """
        self.check_access('read')
        service = self.env['product.product'].sudo().browse(service_id).exists()
        if service.clinic_type not in ROLE_FOR_SERVICE:
            raise UserError(self.env._("Choose a consultation or a grooming service."))
        pet = self.env['pashu.pet'].browse(pet_id or []).exists()
        day = fields.Date.to_date(day)
        opens, closes = (datetime.combine(day, time(hour)) for hour in (OPENS_AT, CLOSES_AT))
        now = to_clinic_time(fields.Datetime.now()).replace(tzinfo=None)
        length = timedelta(minutes=service.duration_min)

        busy = [
            (to_clinic_time(a.start).replace(tzinfo=None), to_clinic_time(a.stop).replace(tzinfo=None), a)
            for a in self._get_busy(opens, closes)]
        rooms = self.env['pashu.room'].search([('kind', '=', service.clinic_type)])
        people = self.env['hr.employee'].sudo().search([('clinic_role', 'in', ('vet', 'groomer'))])
        people = people.sorted(lambda p: (p.clinic_role != 'vet', not p.is_senior, p.name))
        leave = people._get_leave_times(opens, closes)

        staff = []
        for person in people:
            reason, slots, start = self._why_not(person, service, pet, temperament), [], opens
            while not reason and start + length <= closes:
                stop = start + length
                overlapping = [a for a_start, a_stop, a in busy if a_start < stop and a_stop > start]
                taken_rooms = {a.room_id.id for a in overlapping if a.kind == 'consultation'}
                room = rooms.filtered(lambda r: r.id not in taken_rooms)[:1]
                if (start > now and room
                        and not any(a.staff_id == person or (pet and a.pet_id == pet) for a in overlapping)
                        and not any(l_start < stop and l_stop > start for l_start, l_stop in leave[person.id])):
                    slots.append({
                        'start': fields.Datetime.to_string(to_utc(start)),
                        'time': time_label(start),
                        'room_id': room.id,
                        'room': room.name,
                    })
                start = stop
            staff.append({
                'id': person.id,
                'name': person.name,
                'role': person.clinic_role,
                'is_senior': person.is_senior,
                'on_leave': bool(leave[person.id]),
                'reason': reason,
                'slots': slots,
                'booked': [{
                    'id': a.id,
                    'pet': a.pet_id.name,
                    'pet_id': a.pet_id.id,
                    'owner': a.owner_id.name,
                    'phone': a.owner_phone,
                    'service': a.service_id.name,
                    'service_id': a.service_id.id,
                    'bill_id': a.sale_order_id.id,
                    'kind': a.kind,
                    'room': a.room_id.name,
                    'state': a.state,
                    'is_emergency': a.is_emergency,
                    'time': time_label(a_start),
                    'end_time': time_label(a_stop),
                    'start': fields.Datetime.to_string(a.start),
                } for a_start, a_stop, a in busy if a.staff_id == person],
            })
        return {
            'day': fields.Date.to_string(day),
            'service': {'id': service.id, 'name': service.name, 'minutes': service.duration_min},
            'opens': time_label(opens),
            'closes': time_label(closes),
            'staff': staff,
        }

    @api.model
    def vet_day(self, day=None):
        """API: the consultations of one day. Without a day: today, or the next day that has any.

        A vet sees their own pets. The front desk and the manager see everyone's.
        """
        self.check_access('read')
        domain = [('kind', '=', 'consultation'), ('state', 'not in', ('cancelled', 'no_show'))]
        user = self.env.user
        if not self.env.su and not user.has_group('pashumitra.group_front_desk'):
            domain.append(('staff_id', 'in', user.sudo().all_employee_ids.ids))
        midnight = datetime.combine(fields.Date.to_date(day) or clinic_today(), time())
        if not day:
            upcoming = self.sudo().search([*domain, ('start', '>=', to_utc(midnight))], order='start', limit=1)
            if upcoming:
                midnight = datetime.combine(to_clinic_time(upcoming.start).date(), time())
        appointments = self.sudo().search([
            *domain, ('start', '>=', to_utc(midnight)), ('start', '<', to_utc(midnight + timedelta(days=1))),
        ], order='start, id')
        return {
            'day': fields.Date.to_string(midnight.date()),
            'appointments': [{
                'id': a.id, 'time': time_label(to_clinic_time(a.start)), 'pet': a.pet_id.name,
                'staff': a.staff_id.name, 'state': a.state, 'is_emergency': a.is_emergency,
            } for a in appointments],
        }

    @api.model
    def leave_conflicts(self, day_from=None, day_to=None):
        """API: booked appointments whose vet or groomer is on leave, and who could take each one."""
        self.check_access('read')
        day_from = fields.Date.to_date(day_from) or clinic_today()
        day_to = fields.Date.to_date(day_to) or day_from + timedelta(days=14)
        appointments = self.sudo().search([
            ('state', '=', 'booked'),
            ('start', '>=', to_utc(datetime.combine(day_from, time()))),
            ('start', '<', to_utc(datetime.combine(day_to + timedelta(days=1), time()))),
        ], order='start')
        people = self.env['hr.employee'].sudo().search([('clinic_role', 'in', ('vet', 'groomer'))], order='name')
        conflicts = []
        for appointment in appointments.filtered(lambda a: a.staff_id._is_on_leave(a.start, a.stop)):
            start, stop = (to_clinic_time(value).replace(tzinfo=None) for value in (appointment.start, appointment.stop))
            busy = self._get_busy(start, stop).staff_id
            leave = people._get_leave_times(start, stop)
            conflicts.append({
                'id': appointment.id,
                'pet': appointment.pet_id.name,
                'owner': appointment.owner_id.name,
                'phone': appointment.owner_phone,
                'service': appointment.service_id.name,
                'day': fields.Date.to_string(start.date()),
                'time': time_label(start),
                'staff_id': appointment.staff_id.id,
                'staff': appointment.staff_id.name,
                'can_move_to': [
                    {'id': person.id, 'name': person.name} for person in people - busy
                    if not leave[person.id] and not self._why_not(person, appointment.service_id, appointment.pet_id)],
            })
        return conflicts
