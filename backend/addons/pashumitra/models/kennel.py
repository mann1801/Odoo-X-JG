from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import SPECIES


class Kennel(models.Model):
    _name = 'pashu.kennel'
    _description = 'Kennel'
    _order = 'species desc, id'

    name = fields.Char('Code', required=True)
    species = fields.Selection(SPECIES, 'For', required=True)
    active = fields.Boolean(default=True)
    boarding_ids = fields.One2many('pashu.boarding', 'kennel_id')

    _name_unique = models.Constraint('UNIQUE (name)', "There is already a kennel with this code.")

    @api.model
    def free_kennels(self, check_in, check_out, species=None):
        """API: every kennel for these dates, whether it is free, and who is in it.

        The pet leaves on `check_out`, so the kennel can be booked again from that day.
        """
        self.check_access('read')
        check_in, check_out = fields.Date.to_date(check_in), fields.Date.to_date(check_out)
        if not check_in or not check_out or check_out <= check_in:
            raise UserError(self.env._("Check-out must be after check-in."))
        kennels = self.search([('species', '=', species)] if species else [])
        stays = self.env['pashu.boarding'].search([
            ('kennel_id', 'in', kennels.ids), ('state', '!=', 'cancelled'),
            ('check_in', '<', check_out), ('check_out', '>', check_in)], order='check_in')
        by_kennel = stays.grouped('kennel_id')
        free = kennels.filtered(lambda kennel: kennel not in by_kennel)
        return {
            'nights': (check_out - check_in).days,
            'free': {kind: len(free.filtered(lambda k: k.species == kind)) for kind in set(kennels.mapped('species'))},
            'kennels': [{
                'id': kennel.id,
                'name': kennel.name,
                'species': kennel.species,
                'is_free': kennel in free,
                'stays': [{
                    'id': stay.id,
                    'pet': stay.pet_id.name,
                    'check_in': fields.Date.to_string(stay.check_in),
                    'check_out': fields.Date.to_string(stay.check_out),
                    'state': stay.state,
                } for stay in by_kennel.get(kennel, [])],
            } for kennel in kennels],
        }
