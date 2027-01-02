from odoo import api, models
from odoo.fields import Command


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model_create_multi
    def create(self, vals_list):
        users = super().create(vals_list)
        users._join_clinic()
        return users

    def write(self, vals):
        result = super().write(vals)
        if 'group_ids' in vals:
            self._join_clinic()
        return result

    def _join_clinic(self):
        """Anyone with a clinic role works in the clinic's company. Without it, Odoo hides enquiries and bills."""
        clinic = self.env.ref('pashumitra.company_clinic', raise_if_not_found=False)
        staff = self.env.ref('pashumitra.group_staff', raise_if_not_found=False)
        if not clinic or not staff:  # this module is still being installed
            return
        new = self.sudo().filtered(lambda user: staff in user.all_group_ids and clinic not in user.company_ids)
        if new:
            new.write({'company_ids': [Command.link(clinic.id)], 'company_id': clinic.id})
