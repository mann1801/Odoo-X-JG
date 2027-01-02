from datetime import datetime, time, timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .common import clinic_today, time_label, to_clinic_time, to_utc


class Boarding(models.Model):
    _name = 'pashu.boarding'
    _description = 'Boarding Stay'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'check_in desc, id desc'

    name = fields.Char('Reference', default='New', readonly=True, copy=False)
    pet_id = fields.Many2one('pashu.pet', required=True, index=True, ondelete='restrict', tracking=True)
    species = fields.Selection(related='pet_id.species')
    owner_id = fields.Many2one(related='pet_id.owner_id')
    owner_phone = fields.Char(related='pet_id.owner_id.phone')
    kennel_id = fields.Many2one(
        'pashu.kennel', required=True, index=True, ondelete='restrict', tracking=True,
        domain="[('species', '=', species)]")
    check_in = fields.Date(required=True, default=lambda self: clinic_today(), tracking=True)
    check_out = fields.Date(required=True, tracking=True, help="The kennel is free again on this day.")
    nights = fields.Integer(compute='_compute_nights', store=True)
    state = fields.Selection([
        ('booked', 'Booked'),
        ('checked_in', 'Checked In'),
        ('checked_out', 'Checked Out'),
        ('cancelled', 'Cancelled'),
    ], 'Status', required=True, default='booked', index=True, tracking=True, copy=False)
    diet = fields.Char()
    medication = fields.Char()
    medication_time = fields.Float(default=8.0)
    lead_id = fields.Many2one('crm.lead', 'Enquiry', index='btree_not_null', ondelete='set null', copy=False)
    sale_order_id = fields.Many2one(
        'sale.order', 'Bill', index='btree_not_null', ondelete='set null', copy=False, readonly=True)
    task_ids = fields.One2many('pashu.care.task', 'boarding_id')
    task_progress = fields.Float('Care Done (%)', compute='_compute_task_progress')

    _dates = models.Constraint('CHECK (check_out > check_in)', "Check-out must be after check-in.")
    _medication_time = models.Constraint(
        'CHECK (medication_time >= 0 AND medication_time < 24)', "Choose a medication time within the day.")
    _kennel_taken = models.Constraint(
        "EXCLUDE USING gist (kennel_id WITH =, daterange(check_in, check_out) WITH &&) WHERE (state != 'cancelled')",
        "This kennel is booked for those dates.",
    )
    _pet_already_staying = models.Constraint(
        "EXCLUDE USING gist (pet_id WITH =, daterange(check_in, check_out) WITH &&) WHERE (state != 'cancelled')",
        "This pet already has a stay on those dates.",
    )

    def _auto_init(self):
        # The "no overlap" rules above need this PostgreSQL extension.
        self.env.cr.execute('CREATE EXTENSION IF NOT EXISTS btree_gist')
        return super()._auto_init()

    @api.depends('check_in', 'check_out')
    def _compute_nights(self):
        for stay in self:
            stay.nights = (stay.check_out - stay.check_in).days if stay.check_in and stay.check_out else 0

    @api.depends('task_ids.done_at')
    def _compute_task_progress(self):
        for stay in self:
            done = len(stay.task_ids.filtered('done_at'))
            stay.task_progress = 100 * done / len(stay.task_ids) if stay.task_ids else 0

    @api.depends('pet_id.name', 'kennel_id.name')
    def _compute_display_name(self):
        for stay in self:
            stay.display_name = " - ".join(filter(None, [stay.pet_id.name, stay.kennel_id.name])) or stay.name

    @api.constrains('pet_id', 'kennel_id')
    def _check_kennel_type(self):
        for stay in self:
            if stay.kennel_id.species != stay.pet_id.species:
                raise ValidationError(self.env._(
                    "Kennel %(kennel)s is for %(species)ss.",
                    kennel=stay.kennel_id.name, species=stay.kennel_id.species))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('pashu.boarding') or 'New'
        stays = super().create(vals_list)
        stays._build_care_tasks()
        return stays

    def write(self, vals):
        result = super().write(vals)
        if vals.keys() & {'check_in', 'check_out', 'diet', 'medication', 'medication_time'}:
            self._build_care_tasks()
        return result

    def _build_care_tasks(self):
        """Create the checklist for each night. Tasks already done are kept."""
        vals_list = []
        # sudo: the clinic roles can't create or delete care tasks by hand
        self.sudo().task_ids.filtered(lambda task: not task.done_at).unlink()
        for stay in self.filtered(lambda s: s.state != 'cancelled'):
            done = {(task.due_at, task.kind) for task in stay.sudo().task_ids}
            food = f": {stay.diet}" if stay.diet else ""
            plan = [  # (days after the night starts, time, kind, title)
                (0, time(17, 0), 'walk', self.env._("Evening walk")),
                (0, time(18, 0), 'photo', self.env._("Send photo update")),
                (0, time(19, 0), 'meal', self.env._("Evening meal") + food),
                (1, time(7, 0), 'walk', self.env._("Morning walk")),
                (1, time(8, 30), 'meal', self.env._("Morning meal") + food),
            ]
            if stay.medication:
                minutes = min(round(stay.medication_time * 60), 24 * 60 - 1)
                plan.append((1 if minutes < 12 * 60 else 0, time(*divmod(minutes, 60)), 'medication', stay.medication))
            for night in range((stay.check_out - stay.check_in).days):
                for add_days, at, kind, title in plan:
                    day = stay.check_in + timedelta(days=night + add_days)
                    due_at = to_utc(datetime.combine(day, at))
                    if (due_at, kind) not in done:
                        vals_list.append({'boarding_id': stay.id, 'due_at': due_at, 'kind': kind, 'name': title})
        self.env['pashu.care.task'].sudo().create(vals_list)

    def _move_to(self, state, allowed_from):
        for stay in self:
            if stay.state not in allowed_from:
                raise UserError(self.env._(
                    "%(stay)s can't be changed because it is %(state)s.", stay=stay.display_name,
                    state=dict(self._fields['state']._description_selection(self.env))[stay.state].lower()))
        self.write({'state': state})
        self.flush_recordset(['state'])  # so a cancelled kennel is free straight away

    def action_check_in(self):
        self._move_to('checked_in', ('booked',))

    def action_check_out(self):
        self._move_to('checked_out', ('checked_in',))

    def action_cancel(self):
        self._move_to('cancelled', ('booked',))
        self._build_care_tasks()

    def action_rebook(self):
        self._move_to('booked', ('cancelled',))
        self._build_care_tasks()

    def action_bill(self):
        """Open the bill, creating it the first time."""
        bill = self.env['sale.order'].create_bill(boarding_ids=self.ids)
        return self.env['sale.order'].browse(bill['id'])._action_open_bill()

    # ---- APIs ----

    def get_stay(self):
        """API: one stay with its whole care checklist."""
        self.ensure_one()
        self.check_access('read')
        stay, now = self.sudo(), fields.Datetime.now()
        return {
            'id': stay.id,
            'pet_id': stay.pet_id.id,
            'pet': stay.pet_id.name,
            'species': stay.species,
            'allergies': stay.pet_id.allergies,
            'owner': stay.owner_id.name,
            'phone': stay.owner_phone,
            'kennel': stay.kennel_id.name,
            'check_in': fields.Date.to_string(stay.check_in),
            'check_out': fields.Date.to_string(stay.check_out),
            'nights': stay.nights,
            'state': stay.state,
            'diet': stay.diet,
            'medication': stay.medication,
            'bill_id': stay.sale_order_id.id,
            'progress': round(stay.task_progress),
            'tasks': [{
                'id': task.id,
                'name': task.name,
                'kind': task.kind,
                'day': fields.Date.to_string(to_clinic_time(task.due_at).date()),
                'time': time_label(to_clinic_time(task.due_at)),
                'is_done': bool(task.done_at),
                'done_by': task.done_by_id.name,
                'is_late': not task.done_at and task.due_at < now,
            } for task in stay.task_ids.sorted('due_at')],
        }
