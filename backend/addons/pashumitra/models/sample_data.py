"""Stock and past bills for the demo. Only loaded with Odoo's sample data."""
from datetime import timedelta

from odoo import api, models

from .common import clinic_today

# (product, batch, expires in days, quantity). One vaccine batch is nearly out of date and one medicine is low.
BATCHES = [
    ('rabies', 'RB-01', 200, 30),
    ('7in1', 'SV-01', 6, 4),
    ('7in1', 'SV-02', 240, 25),
    ('deworming', 'DW-01', 300, 150),
    ('tick_flea', 'TF-01', 180, 5),
    ('antibiotic', 'AB-01', 90, 300),
    ('antibiotic', 'AB-02', 400, 200),
    ('ear_drops', 'ED-01', 150, 40),
    ('dog_food', 'DF-01', 120, 40),
    ('cat_food', 'CF-01', 120, 30),
]
MINIMUM = {
    'rabies': 10, '7in1': 10, 'deworming': 20, 'tick_flea': 10,
    'antibiotic': 50, 'ear_drops': 8, 'dog_food': 5, 'cat_food': 5,
}
# (days ago, pet, [(product, quantity)], how it was paid: None = not paid, a number = only that much in cash)
BILLS = [
    (28, 'goldie', [('service_boarding', 4)], 'upi'),
    (28, 'sunny', [('service_boarding', 4), ('service_grooming', 1)], 'upi'),
    (26, 'tiger', [('service_consultation', 1), ('product_deworming', 2)], 'cash'),
    (24, 'luna', [('service_grooming', 1)], 'card'),
    (21, 'rocky', [('service_boarding', 3)], 'card'),
    (19, 'goldie', [('service_wellness', 1)], 5000),
    (17, 'misty', [('service_consultation', 1), ('product_ear_drops', 1), ('product_cat_food', 2)], 'upi'),
    (15, 'coco', [('service_grooming', 1)], None),
    (12, 'oreo', [('service_consultation', 1), ('product_antibiotic', 20)], 'cash'),
    (10, 'bruno', [('product_dog_food', 2)], 'upi'),
    (8, 'tiger', [('service_grooming', 1), ('product_tick_flea', 1)], 'card'),
    (6, 'rocky', [('product_dog_food', 1), ('product_deworming', 4)], 'cash'),
    (3, 'luna', [('service_consultation', 1), ('product_antibiotic', 10)], 'upi'),
    (1, 'misty', [('service_grooming', 1)], None),
    (0, 'coco', [('service_consultation', 1), ('product_ear_drops', 1)], 'upi'),
]


class SampleData(models.AbstractModel):
    _name = 'pashu.sample.data'
    _description = 'Clinic Sample Data'

    @api.model
    def _load(self):
        """Runs once: later updates find the batches and leave everything alone."""
        clinic = self.env['res.company']._get_clinic()
        clinic._set_up_clinic()
        self = self.sudo().with_company(clinic)
        if not self.env['stock.lot'].search_count([('company_id', '=', clinic.id), ('name', '=', 'SV-01')], limit=1):
            self._add_stock(clinic._get_warehouse())
            self._add_bills()

    def _ref(self, name):
        return self.env.ref(f'pashumitra.{name}').with_env(self.env)

    def _add_stock(self, warehouse):
        for name, batch, days, quantity in BATCHES:
            product = self._ref(f'product_{name}')
            lot = self.env['stock.lot'].create({
                'name': batch, 'product_id': product.id, 'company_id': warehouse.company_id.id,
                'expiration_date': clinic_today() + timedelta(days=days)})
            self.env['stock.quant'].with_context(inventory_mode=True).create({
                'product_id': product.id, 'lot_id': lot.id, 'location_id': warehouse.lot_stock_id.id,
                'inventory_quantity': quantity}).action_apply_inventory()
        self.env['stock.warehouse.orderpoint'].create([{
            'product_id': self._ref(f'product_{name}').id, 'warehouse_id': warehouse.id,
            'location_id': warehouse.lot_stock_id.id, 'trigger': 'manual',
            'product_min_qty': minimum, 'product_max_qty': 3 * minimum,
        } for name, minimum in MINIMUM.items()])

    def _add_bills(self):
        for days, pet_name, items, payment in BILLS:
            pet, day = self._ref(f'pet_{pet_name}'), clinic_today() - timedelta(days=days)
            bill = self.env['sale.order'].create({'partner_id': pet.owner_id.id, 'company_id': self.env.company.id})
            # Bruno's vet visit in demo/bookings.xml is on this bill too
            for appointment in pet.appointment_ids.filtered(lambda a: a.start.date() == day and not a.sale_order_id):
                bill._add_appointment(appointment)
            for name, quantity in items:
                bill._add_item(self._ref(name).id, quantity, pet.id)
            bill._confirm_bill(day)
            if isinstance(payment, str):
                bill._pay(payment, None, day)
            elif payment:
                bill._pay('cash', payment, day)
        # Snoopy's owner paid half when the stay was booked
        stay = self.env['pashu.boarding'].search([('pet_id', '=', self._ref('pet_snoopy').id)], limit=1)
        if stay and not stay.sale_order_id:
            bill = self.env['sale.order'].browse(self.env['sale.order'].create_bill(boarding_ids=stay.ids)['id'])
            bill.with_env(self.env)._pay_advance('upi', 50, clinic_today())
