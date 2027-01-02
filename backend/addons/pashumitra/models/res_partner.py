from odoo import api, fields, models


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
