from odoo import fields, models


class Room(models.Model):
    _name = 'pashu.room'
    _description = 'Clinic Room'
    _order = 'name'

    name = fields.Char(required=True)
    kind = fields.Selection([('consultation', 'Consultation'), ('grooming', 'Grooming')], required=True)
    active = fields.Boolean(default=True)

    _name_unique = models.Constraint('UNIQUE (name)', "There is already a room with this name.")
