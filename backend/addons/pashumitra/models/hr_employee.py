from datetime import datetime, time, timedelta

from odoo import fields, models

from .common import to_clinic_time

CLINIC_ROLES = [('vet', 'Vet'), ('groomer', 'Groomer'), ('caretaker', 'Caretaker')]


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    clinic_role = fields.Selection(CLINIC_ROLES, index=True)
    is_senior = fields.Boolean('Senior', help="Only a senior groomer can take anxious or reactive pets.")

    def _get_leave_times(self, start, stop):
        """Approved leave between two clinic times, as {employee id: [(start, stop), ...]}.

        Odoo saves a full day of leave as office hours only, but the clinic is open longer,
        so this uses the days and hours that were requested.
        """
        leaves = self.env['hr.leave'].sudo().search([
            ('employee_id', 'in', self.ids),
            ('state', '=', 'validate'),
            ('request_date_from', '<=', stop.date()),
            ('request_date_to', '>=', start.date()),
        ])
        times = {employee_id: [] for employee_id in self.ids}
        for leave in leaves:
            first_hour, last_hour = 0, 24
            if leave.work_entry_type_request_unit == 'hour':
                first_hour, last_hour = leave.request_hour_from, leave.request_hour_to
            elif leave.work_entry_type_request_unit == 'half_day':
                first_hour = 13 if leave.request_date_from_period == 'pm' else 0
                last_hour = 13 if leave.request_date_to_period == 'am' else 24
            leave_start = datetime.combine(leave.request_date_from, time()) + timedelta(hours=first_hour)
            leave_stop = datetime.combine(leave.request_date_to, time()) + timedelta(hours=last_hour)
            if leave_start < stop and leave_stop > start:
                times[leave.employee_id.id].append((leave_start, leave_stop))
        return times

    def _is_on_leave(self, start, stop):
        """Is this person on approved leave at any time between these two UTC times?"""
        self.ensure_one()
        start, stop = (to_clinic_time(value).replace(tzinfo=None) for value in (start, stop))
        return bool(self._get_leave_times(start, stop)[self.id])


class HrEmployeePublic(models.Model):
    """What staff without HR access can see about each other."""
    _inherit = 'hr.employee.public'

    clinic_role = fields.Selection(CLINIC_ROLES, readonly=True)
    is_senior = fields.Boolean('Senior', readonly=True)
