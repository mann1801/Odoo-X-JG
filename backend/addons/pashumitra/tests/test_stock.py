import json

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .test_api import ApiCase


@tagged('post_install', '-at_install')
class TestStockNotices(ApiCase):

    def setUp(self):
        super().setUp()
        self.add_batch(self.medicine, 'GOOD', 100, 20)
        self.stock = self.env['pashu.stock'].with_user(self.manager)

    def row(self):
        return next(row for row in self.stock.levels() if row['id'] == self.medicine.id)

    def notices(self):
        return [n for n in self.stock.notices() if n['product_id'] == self.medicine.id]

    def activities(self):
        return self.env['mail.activity'].search([
            ('res_model', '=', 'product.product'), ('res_id', '=', self.medicine.id),
            ('user_id', '=', self.manager.id)])

    def test_limits_and_notices(self):
        self.assertEqual((self.row()['left'], self.row()['status']), (20, 'no_limits'))
        self.assertFalse(self.notices() or self.activities())
        self.stock.set_limits(self.medicine.id, 5, 15)
        self.assertEqual([n['status'] for n in self.notices()], ['high'])
        self.assertIn("more than your limit of 15", self.activities().summary)
        kinds = {a['kind'] for a in self.env['pashu.dashboard'].with_user(self.manager).alerts()
                 if self.medicine.id in a['ids']}
        self.assertEqual(kinds, {'high_stock'})
        self.stock.set_limits(self.medicine.id, 5, 30)
        self.assertEqual(self.row()['status'], 'ok')
        self.assertFalse(self.notices() or self.activities(), "It goes away by itself")
        json.dumps(self.stock.levels())
        rules = self.env['stock.warehouse.orderpoint'].search([('product_id', '=', self.medicine.id)])
        self.assertEqual((len(rules), rules.trigger), (1, 'manual'))

    def test_a_sale_by_the_front_desk_notifies_the_manager(self):
        self.stock.set_limits(self.medicine.id, 5, 30)
        mails = self.env['mail.mail'].search_count([])
        bill = self.shop_bill((self.medicine, 16))
        self.bills(bill).confirm_bill()
        self.assertEqual(self.notices()[0]['message'], "Api Tablet: 4 left")
        activity = self.activities()
        self.assertEqual((len(activity), activity.summary), (1, "Api Tablet: 4 left"))
        self.assertEqual(activity.activity_type_id, self.env.ref('pashumitra.activity_low_stock'))
        self.assertEqual(self.env['mail.mail'].search_count([]), mails, "No emails")
        self.add_batch(self.medicine, 'NEW', 100, 10)
        self.assertFalse(self.activities())

    def test_wrong_limits(self):
        for low, high in ((5, 5), (6, 5), (-1, 5), ('1', 5), (None, 5), (1, False), (1, float('nan'))):
            with self.subTest(low=low, high=high), self.assertRaises(UserError):
                self.stock.set_limits(self.medicine.id, low, high)
        with self.assertRaises(UserError):
            self.stock.set_limits(self.consultation.id, 1, 5)

    def test_only_the_manager(self):
        for user in (self.desk, self.vet_user, self.caretaker):
            stock = self.env['pashu.stock'].with_user(user)
            for function in (stock.levels, stock.notices, lambda s=stock: s.set_limits(self.medicine.id, 1, 5)):
                with self.subTest(user.name), self.assertRaises(AccessError):
                    function()

    def test_odoo_keeps_the_limits(self):
        office = self.env['product.product'].create({'name': "Chair", 'type': 'consu', 'is_storable': True})
        rules = self.env['stock.warehouse.orderpoint'].create([{
            'product_id': product.id, 'warehouse_id': self.warehouse.id, 'company_id': self.clinic.id, 'trigger': 'manual',
            'location_id': self.warehouse.lot_stock_id.id, 'product_min_qty': low, 'product_max_qty': 30,
        } for product, low in ((self.medicine, 5), (office, 0))])
        self.env['stock.warehouse.orderpoint']._unlink_processed_orderpoints()
        self.assertEqual(rules.exists().product_id, self.medicine, "Odoo may still clean up its own rules")
        self.assertEqual((self.row()['low'], self.row()['high']), (5, 30))
