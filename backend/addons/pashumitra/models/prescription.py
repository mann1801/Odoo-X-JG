from odoo import fields, models


class Prescription(models.Model):
    _name = 'pashu.prescription'
    _description = 'Prescribed Medicine'
    _order = 'visit_id desc, id'
    _rec_name = 'product_id'

    visit_id = fields.Many2one('pashu.visit', required=True, index=True, ondelete='cascade')
    pet_id = fields.Many2one(related='visit_id.pet_id')
    product_id = fields.Many2one(
        'product.product', 'Medicine', required=True, index=True, ondelete='restrict',
        domain="[('clinic_type', '=', 'medicine')]")
    dosage = fields.Char(required=True)
    quantity = fields.Integer(required=True, default=1, help="Units to bill and take from stock.")

    _quantity_positive = models.Constraint('CHECK (quantity > 0)', "The medicine quantity must be more than zero.")
