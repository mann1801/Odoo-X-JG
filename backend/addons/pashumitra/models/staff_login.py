"""The manager gives a vet, groomer or caretaker a login, with the role they have in the clinic."""
from odoo import api, fields, models
from odoo.addons.base.models.res_users import check_identity
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Command

MIN_PASSWORD = 8


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    def action_set_login(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': self.env._("Login for %s", self.name),
            'res_model': 'pashu.staff.login', 'view_mode': 'form', 'target': 'new',
            'context': {'default_employee_id': self.id, 'dialog_size': 'medium'}}


class StaffLogin(models.TransientModel):
    _name = 'pashu.staff.login'
    _description = 'Login for Clinic Staff'
    _transient_max_hours = 0.1

    employee_id = fields.Many2one('hr.employee', required=True, readonly=True, ondelete='cascade')
    clinic_role = fields.Selection(related='employee_id.clinic_role')
    user_id = fields.Many2one(related='employee_id.user_id')
    login = fields.Char('Email', compute='_compute_login', store=True, precompute=True, readonly=False, required=True)
    password = fields.Char()

    @api.depends('employee_id')
    def _compute_login(self):
        for wizard in self:
            wizard.login = wizard.employee_id.user_id.login or wizard.employee_id.work_email

    # Checked when Odoo saves the window, so a refused password is never stored
    @api.constrains('login', 'password')
    def _check_login(self):
        for wizard in self:
            login = (wizard.login or '').strip().lower()
            if not login:
                raise ValidationError(self.env._("Enter an email."))
            if wizard.password and len(wizard.password) < MIN_PASSWORD:
                raise ValidationError(self.env._("The password needs at least %s characters.", MIN_PASSWORD))
            user = wizard.employee_id.sudo().user_id
            if self.env['res.users'].sudo().with_context(active_test=False).search_count(
                    [('login', '=ilike', login.replace('\\', r'\\').replace('_', r'\_').replace('%', r'\%')),
                     ('id', '!=', user.id)], limit=1):
                raise ValidationError(self.env._("Someone else already logs in with %s. Use another email.", login))

    @check_identity
    def action_save(self):
        """Odoo asks for the manager's own password first if they logged in a while ago."""
        self._save()
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {
                'type': 'success', 'message': self.env._("%s can log in now.", self.employee_id.name),
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    def _save(self):
        self.ensure_one()
        if not self.env.user.has_group('pashumitra.group_manager'):
            raise AccessError(self.env._("Only the clinic manager can give staff a login."))
        self.employee_id.check_access('write')
        employee, login, password = self.employee_id.sudo(), self.login.strip().lower(), self.password
        if not employee.clinic_role:
            raise UserError(self.env._("Choose the person's clinic role first."))
        role, user = self.env.ref(f'pashumitra.group_{employee.clinic_role}'), employee.user_id
        if user:
            if user.share or any(user.has_group(group) for group in (
                    'pashumitra.group_manager', 'base.group_erp_manager', 'base.group_system')):
                raise UserError(self.env._("This is a manager's login. Change it in Settings > Users."))
            user.write({'login': login, 'group_ids': [Command.link(role.id)]})
            if password:
                user._change_password(password)
        else:
            if not password:
                raise UserError(self.env._("Enter a password."))
            clinic = self.env['res.company']._get_clinic()
            employee.user_id = self.env['res.users'].sudo().with_context(no_reset_password=True).create({
                'name': employee.name, 'login': login, 'password': password,
                'email': login if '@' in login else False, 'partner_id': employee.work_contact_id.id,
                'company_id': clinic.id, 'company_ids': [Command.set(clinic.ids)],
                'group_ids': [Command.set(role.ids)]})
        self.password = False  # don't keep it in this table
