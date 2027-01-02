from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Command

from .common import phone_digits


class ResPartner(models.Model):
    _inherit = 'res.partner'

    pet_ids = fields.One2many('pashu.pet', 'owner_id', groups='pashumitra.group_staff')
    pet_count = fields.Integer(compute='_compute_pet_count', groups='pashumitra.group_staff')

    @api.depends('pet_ids')
    def _compute_pet_count(self):
        for partner in self:
            partner.pet_count = len(partner.pet_ids)

    def action_view_pets(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Pets"),
            'res_model': 'pashu.pet',
            'view_mode': 'kanban,list,form',
            'domain': [('owner_id', '=', self.id)],
            'context': {'default_owner_id': self.id},
        }

    def invite_to_app(self):
        """API: give a pet parent their own login, and the secret token for a link where they choose a password.

        Call it again for a new link, if they forgot the password. Nothing is sent: the front desk shares the link.
        """
        self.ensure_one()
        if not self.env.user.has_group('pashumitra.group_front_desk'):
            raise AccessError(self.env._("Only the front desk can give a pet parent a login."))
        owner, Users = self.sudo(), self.env['res.users'].sudo().with_context(active_test=False)
        if not owner.pet_ids:
            raise UserError(self.env._("%s has no pets here yet.", owner.name))
        user = Users.search([('partner_id', '=', owner.id)])
        if not user:
            login = phone_digits(owner.phone)
            if not login:
                raise UserError(self.env._("Add a 10-digit phone number for %s first. It becomes the login.", owner.name))
            if Users.search_count([('login', '=', login)], limit=1):
                raise UserError(self.env._("Another person already logs in with the phone number %s.", owner.phone))
            clinic = self.env['res.company']._get_clinic()
            user = Users._create_user_from_template({
                'login': login, 'partner_id': owner.id,
                'company_id': clinic.id, 'company_ids': [Command.set(clinic.ids)]})
        elif len(user) > 1 or not user._is_portal():  # never make a password link for someone on the team
            raise UserError(self.env._("%s already has a staff login.", owner.name))
        elif not user.active:
            raise UserError(self.env._("The login of %s was switched off. A manager can turn it on in Odoo.", owner.name))
        owner.signup_prepare()
        return {'name': owner.name, 'login': user.login, 'token': owner._generate_signup_token()}

    @api.model
    def _get_invited_parent(self, token):
        """The login that an invitation link is for. Odoo checks that the link is unused and not too old."""
        try:
            partner = self.sudo()._get_partner_from_token(token) if isinstance(token, str) else None
        except ValueError:  # not a token at all
            partner = None
        user = partner.user_ids if partner else self.env['res.users']
        if len(user) != 1 or not user._is_portal():
            raise UserError(self.env._("This link was already used or is too old. Ask the clinic for a new one."))
        return user
