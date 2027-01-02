from odoo import api, fields, models
from odoo.fields import Command

from .common import SPECIES
from .res_company import GST_FOR_TYPE


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    clinic_type = fields.Selection([
        ('consultation', 'Consultation'),
        ('grooming', 'Grooming'),
        ('boarding', 'Boarding'),
        ('wellness_plan', 'Wellness Plan'),
        ('puppy_pack', 'Puppy Pack'),
        ('medicine', 'Medicine'),
        ('vaccine', 'Vaccine'),
        ('food', 'Pet Food'),
    ], index=True, help="What the clinic uses this product for.")
    duration_min = fields.Integer('Duration (minutes)', help="How long an appointment for this service takes.")
    vaccine_species = fields.Selection(SPECIES, 'Vaccine For', help="Leave empty if it suits dogs and cats.")
    series_doses = fields.Integer('Doses in First Course', default=1)
    series_gap_days = fields.Integer('Days Between Doses', default=21)
    booster_days = fields.Integer('Days Until Booster', default=365)

    _bookable_duration = models.Constraint(
        "CHECK (clinic_type IS NULL OR clinic_type NOT IN ('consultation', 'grooming') OR duration_min > 0)",
        "A consultation or grooming service needs a duration in minutes.",
    )
    _vaccine_schedule = models.Constraint(
        "CHECK (clinic_type IS NULL OR clinic_type != 'vaccine'"
        " OR (series_doses > 0 AND series_gap_days > 0 AND booster_days > 0))",
        "Vaccine doses and days must be more than zero.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        products = super().create(vals_list)
        products.filtered('clinic_type')._set_up_for_clinic()
        return products

    def _set_up_for_clinic(self):
        """Price new clinic products in rupees and give them the GST for their type."""
        clinic = self.env['res.company']._get_clinic()
        if not clinic.chart_template:
            return  # the clinic's accounts are still being installed
        usual_taxes = clinic.account_sale_tax_id  # Odoo fills this in on every new product
        for product in self.sudo().filtered(lambda p: not p.company_id):
            chosen = product.taxes_id.filtered(lambda tax: tax.company_id == clinic) - usual_taxes
            product.write({
                # without a company, Odoo reads the price in the main company's currency
                'company_id': clinic.id,
                'taxes_id': [Command.set((chosen or clinic._get_gst(GST_FOR_TYPE[product.clinic_type])).ids)],
                'supplier_taxes_id': [Command.set(
                    product.supplier_taxes_id.filtered(lambda tax: tax.company_id == clinic).ids)],
            })
