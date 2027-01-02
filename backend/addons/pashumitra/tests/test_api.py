import json
from datetime import date, datetime, timedelta
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tests import HttpCase, new_test_user, tagged

from ..models.common import clinic_today
from .test_clinic import TestClinic


class ApiCase(TestClinic):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.clinic = cls.env['res.company']._get_clinic()
        cls.warehouse = cls.clinic._get_warehouse()
        cls.desk, cls.vet_user, cls.caretaker, cls.manager = (
            new_test_user(cls.env, f'api_{role}', groups=f'pashumitra.group_{role}',
                          company_id=cls.clinic.id, company_ids=[Command.set(cls.clinic.ids)])
            for role in ('front_desk', 'vet', 'caretaker', 'manager'))
        cls.medicine, cls.vaccine = cls.env['product.product'].create([{
            'name': name, 'type': 'consu', 'is_storable': True, 'tracking': 'lot', 'use_expiration_date': True,
            'clinic_type': kind, 'list_price': price, 'series_doses': 2,
        } for name, kind, price in (("Api Tablet", 'medicine', 100), ("Api Vaccine", 'vaccine', 400))])
        cls.boarding = cls.env.ref('pashumitra.service_boarding')
        cls.wellness = cls.env.ref('pashumitra.service_wellness')

    def add_batch(self, product, name, days, quantity):
        lot = self.env['stock.lot'].create({
            'name': name, 'product_id': product.id, 'company_id': self.clinic.id,
            'expiration_date': clinic_today() + timedelta(days=days)})
        self.env['stock.quant'].with_context(inventory_mode=True).create({
            'product_id': product.id, 'lot_id': lot.id, 'location_id': self.warehouse.lot_stock_id.id,
            'inventory_quantity': quantity}).action_apply_inventory()
        return lot

    def left(self, lot):
        return sum(self.env['stock.quant'].search([
            ('lot_id', '=', lot.id), ('location_id', 'child_of', self.warehouse.lot_stock_id.id)]).mapped('quantity'))

    def bills(self, bill=None):
        return self.env['sale.order'].with_user(self.desk).browse(bill['id'] if bill else [])

    def shop_bill(self, *items, pet=None):
        return self.bills().create_bill(owner_id=self.owner.id, items=[
            {'product_id': product.id, 'quantity': quantity, 'pet_id': (pet or self.dog).id}
            for product, quantity in items])

    def items(self, bill):
        return {item['name']: item for section in bill['sections'] for item in section['items']}


@tagged('post_install', '-at_install')
class TestBookingApis(ApiCase):

    def enquiry(self, **vals):
        return self.env['crm.lead'].with_user(self.desk).create({
            'name': "Call", 'type': 'opportunity', 'enquiry_source': 'call', 'contact_name': "New Owner",
            'phone': "+91 98765 43210", 'pet_name': "Pup", 'pet_species': 'dog', 'pet_weight_kg': 3,
            'clinic_service_id': self.consultation.id, **vals})

    def test_convert_creates_the_owner_and_pet_once(self):
        lead = self.enquiry()
        first, second = lead.convert(), lead.convert()
        self.assertTrue(first['is_new_owner'] and first['is_new_pet'])
        self.assertFalse(second['is_new_owner'] or second['is_new_pet'])
        self.assertEqual((first['owner_id'], first['pet_id']), (second['owner_id'], second['pet_id']))
        pet = self.env['pashu.pet'].browse(first['pet_id'])
        self.assertEqual((pet.name, pet.weight_kg, pet.owner_id.phone), ("Pup", 3, "+91 98765 43210"))

    def test_convert_finds_the_family_by_phone(self):
        first = self.enquiry().convert()
        again = self.enquiry(phone="9876543210", pet_name="pup").convert()
        self.assertEqual((again['owner_id'], again['pet_id']), (first['owner_id'], first['pet_id']))
        sibling = self.enquiry(phone="098765 43210", pet_name="Second").convert()
        self.assertEqual(sibling['owner_id'], first['owner_id'])
        self.assertTrue(sibling['is_new_pet'])

    def test_convert_needs_the_details(self):
        with self.assertRaisesRegex(UserError, "pet's name"):
            self.enquiry(pet_name=False).convert()
        with self.assertRaisesRegex(UserError, "phone"):
            self.enquiry(phone=False).convert()

    def slots(self, service, pet, person):
        day = self.env['pashu.appointment'].with_user(self.desk).free_slots(service.id, '2031-03-03', pet.id)
        return next(staff for staff in day['staff'] if staff['id'] == person.id)

    def test_every_free_slot_can_be_booked(self):
        self.book()
        staff = self.slots(self.consultation, self.dog_2, self.vet)
        times = [slot['time'] for slot in staff['slots']]
        self.assertEqual((times[0], times[-1], len(times)), ("9:00 AM", "7:40 PM", 32))
        self.assertNotIn("10:00 AM", times)
        self.assertEqual([booked['pet'] for booked in staff['booked']], ["Dog"])
        for slot in (staff['slots'][0], staff['slots'][-1]):
            self.book(pet_id=self.dog_2.id, start=slot['start'], room_id=slot['room_id'])

    def test_free_slots_need_a_room_and_a_free_pet(self):
        self.book()
        # this pet is busy at 10:00, whoever the vet is
        self.assertNotIn("10:00 AM", [s['time'] for s in self.slots(self.consultation, self.dog, self.vet_2)['slots']])
        slot = next(s for s in self.slots(self.consultation, self.cat, self.vet_2)['slots'] if s['time'] == "10:00 AM")
        self.assertEqual(slot['room_id'], self.room_2.id, "Room 1 is taken")
        self.book(pet_id=self.dog_2.id, staff_id=self.vet_2.id, room_id=self.room_2.id)
        vet_3 = self.env['hr.employee'].create({'name': "Test Vet 3", 'clinic_role': 'vet'})
        self.assertNotIn("10:00 AM", [s['time'] for s in self.slots(self.consultation, self.cat, vet_3)['slots']])

    def test_free_slots_for_an_anxious_pet(self):
        junior = self.slots(self.grooming, self.cat, self.groomer)
        self.assertFalse(junior['slots'])
        self.assertIn("senior groomer", junior['reason'])
        self.assertEqual(len(self.slots(self.grooming, self.cat, self.senior)['slots']), 11)

    def test_no_slots_in_the_past(self):
        day = self.env['pashu.appointment'].free_slots(self.consultation.id, clinic_today() - timedelta(days=1))
        self.assertFalse(any(staff['slots'] for staff in day['staff']))

    def give_leave(self, employee, day):
        kind = self.env['hr.leave'].search([], limit=1).work_entry_type_id or self.env['hr.work.entry.type'].search(
            [('requires_allocation', '=', False), ('request_unit', '=', 'day')], limit=1)
        leave = self.env['hr.leave'].with_context(leave_skip_state_check=True).create({
            'employee_id': employee.id, 'work_entry_type_id': kind.id,
            'request_date_from': day, 'request_date_to': day})
        if leave.state != 'validate':
            leave.action_approve()
        self.assertEqual(leave.state, 'validate')

    def test_leave_conflicts_and_moving_them(self):
        appointment = self.book(service_id=self.grooming.id, room_id=self.bay.id, staff_id=self.groomer.id)
        busy = self.env['hr.employee'].create({'name': "Test Busy", 'clinic_role': 'groomer'})
        self.book(service_id=self.grooming.id, room_id=self.bay.id, staff_id=busy.id, pet_id=self.dog_2.id)
        Appointment = self.env['pashu.appointment'].with_user(self.desk)
        self.assertFalse(Appointment.leave_conflicts('2031-03-03', '2031-03-03'))
        self.give_leave(self.groomer, date(2031, 3, 3))
        self.assertFalse(self.slots(self.grooming, self.dog, self.groomer)['slots'])
        [conflict] = Appointment.leave_conflicts('2031-03-03', '2031-03-03')
        options = [person['id'] for person in conflict['can_move_to']]
        self.assertEqual((conflict['id'], conflict['time']), (appointment.id, "10:00 AM"))
        self.assertIn(self.senior.id, options)
        self.assertNotIn(busy.id, options)
        self.assertNotIn(self.vet.id, options)
        appointment.with_user(self.desk).staff_id = self.senior
        self.assertFalse(Appointment.leave_conflicts('2031-03-03', '2031-03-03'))

    def test_health_card_for_any_staff(self):
        visit = self.env['pashu.visit'].create({
            'pet_id': self.dog.id, 'vet_id': self.vet.id, 'diagnosis': "Healthy", 'weight_kg': 12,
            'prescription_ids': [Command.create({'product_id': self.medicine.id, 'dosage': "1 a day"})],
            'vaccination_ids': [Command.create({'product_id': self.vaccine.id})]})
        with self.assertRaises(AccessError):
            visit.with_user(self.caretaker).read(['diagnosis'])
        card = self.dog.with_user(self.caretaker).health_card()
        self.assertEqual(card['weight_kg'], 12)
        self.assertEqual(card['visits'][0]['medicines'][0]['dosage'], "1 a day")
        self.assertEqual((card['vaccines'][0]['dose'], card['next_vaccine']['dose']), ("Dose 1 of 2", "Dose 2 of 2"))
        self.assertNotIn("Api Vaccine", card['vaccines_not_given'])
        json.dumps(card)
        with self.assertRaises(AccessError):
            self.dog.with_user(new_test_user(self.env, 'api_outsider')).health_card()

    def test_free_kennels(self):
        self.stay()
        Kennel = self.env['pashu.kennel'].with_user(self.desk)

        def is_free(check_in, check_out):
            kennels = Kennel.free_kennels(check_in, check_out, 'dog')['kennels']
            self.assertEqual({kennel['species'] for kennel in kennels}, {'dog'})
            return next(kennel['is_free'] for kennel in kennels if kennel['id'] == self.dog_kennel.id)

        self.assertFalse(is_free('2031-03-05', '2031-03-08'))
        self.assertTrue(is_free('2031-03-06', '2031-03-08'), "Free again on the check-out day")
        self.assertTrue(is_free('2031-03-01', '2031-03-03'))
        with self.assertRaisesRegex(UserError, "after check-in"):
            Kennel.free_kennels('2031-03-05', '2031-03-05')

    def test_mark_done(self):
        task = self.stay().task_ids[0].with_user(self.caretaker)
        done = task.mark_done()
        self.assertEqual(done['done_by'], self.caretaker.name)
        self.assertTrue(done['done_at'])
        self.assertFalse(task.mark_done(False)['done_at'])
        with self.assertRaises(AccessError):
            task.with_user(self.desk).mark_done()


@tagged('post_install', '-at_install')
class TestBillingApis(ApiCase):

    def visit_bill(self, **extra):
        appointment = self.book()
        self.env['pashu.visit'].create({
            'appointment_id': appointment.id, 'diagnosis': "Healthy",
            'prescription_ids': [Command.create({'product_id': self.medicine.id, 'dosage': "1", 'quantity': 3})],
            'vaccination_ids': [Command.create({'product_id': self.vaccine.id})]})
        return appointment, self.bills().create_bill(appointment_ids=appointment.ids, **extra)

    def test_bill_from_a_visit(self):
        appointment, bill = self.visit_bill(items=[{'product_id': self.grooming.id, 'pet_id': self.dog.id}])
        medical, care = bill['sections']
        self.assertEqual([item['quantity'] for item in medical['items']], [1, 3, 1])
        self.assertEqual((medical['subtotal'], care['subtotal']), (1200, 1500))
        self.assertEqual({name: item['gst_percent'] for name, item in self.items(bill).items()}, {
            "Vet Consultation": 0, "Api Tablet": 5, "Api Vaccine": 5, "Full Grooming Session": 18})
        # 5% of 700 is 35, 18% of 1500 is 270
        self.assertEqual((bill['cgst'], bill['sgst'], bill['gst'], bill['total']), (152.5, 152.5, 305, 3005))
        self.assertEqual((bill['state'], bill['due']), ('draft', 3005))
        order = self.env['sale.order'].browse(bill['id'])
        self.assertEqual(order.currency_id.name, 'INR')
        self.assertEqual(appointment.sale_order_id, order)
        json.dumps(bill)

    def test_same_appointment_gives_the_same_bill(self):
        appointment, bill = self.visit_bill()
        appointment.visit_ids.prescription_ids.quantity = 5
        again = self.bills().create_bill(appointment_ids=appointment.ids)
        self.assertEqual((again['id'], self.items(again)["Api Tablet"]['quantity']), (bill['id'], 3))
        fresh = self.bills().create_bill(appointment_ids=appointment.ids, refresh=True)
        self.assertEqual((fresh['id'], self.items(fresh)["Api Tablet"]['quantity']), (bill['id'], 5))
        self.assertEqual(len(self.items(fresh)), 3)

    def test_who_and_what_can_be_billed(self):
        other = self.env['res.partner'].create({'name': "Other Owner"})
        appointment = self.book()
        with self.assertRaisesRegex(UserError, "one owner"):
            self.bills().create_bill(appointment_ids=appointment.ids, owner_id=other.id)
        with self.assertRaises(AccessError):
            self.env['sale.order'].with_user(self.vet_user).create_bill(appointment_ids=appointment.ids)
        bill = self.bills().create_bill(appointment_ids=appointment.ids)
        appointment.action_cancel()
        with self.assertRaisesRegex(UserError, "cancelled"):
            self.bills(bill).confirm_bill()
        with self.assertRaisesRegex(UserError, "cancelled"):
            self.bills().create_bill(appointment_ids=appointment.ids)

    def test_add_and_remove_items(self):
        bill = self.shop_bill((self.medicine, 1))
        bill = self.bills(bill).add_item(self.grooming.id, 1, self.dog.id)
        self.assertEqual(len(bill['sections'][1]['items']), 1)
        bill = self.bills(bill).remove_item(bill['sections'][1]['items'][0]['id'])
        self.assertFalse(bill['sections'][1]['items'])
        order = self.env['sale.order'].browse(bill['id'])
        self.assertEqual(order.order_line.filtered('display_type').mapped('name'), ["Medical and pharmacy"])
        for wrong in ({'quantity': 0}, {'quantity': -1}):
            with self.assertRaisesRegex(UserError, "more than zero"):
                self.bills(bill).add_item(self.medicine.id, **wrong)

    def test_confirm_uses_the_batch_that_expires_first(self):
        expired = self.add_batch(self.medicine, 'OLD', -2, 50)
        later = self.add_batch(self.medicine, 'LATER', 100, 10)
        soon = self.add_batch(self.medicine, 'SOON', 5, 4)
        bill = self.shop_bill((self.medicine, 6))
        self.assertEqual((bill['stock'][0]['batch'], bill['stock'][0]['left']), ('SOON', 14))
        bill = self.bills(bill).confirm_bill()
        self.assertTrue(bill['number'].startswith('INV/'))
        self.assertEqual((self.left(expired), self.left(soon), self.left(later)), (50, 0, 8))
        for change in (lambda b: b.confirm_bill(), lambda b: b.add_item(self.medicine.id),
                       lambda b: b.pay_advance('cash')):
            with self.assertRaises(UserError):
                change(self.bills(bill))
        self.assertEqual(self.left(later), 8)

    def test_not_enough_stock_changes_nothing(self):
        self.add_batch(self.medicine, 'OLD', -2, 50)
        lot = self.add_batch(self.medicine, 'NEW', 100, 2)
        bill = self.shop_bill((self.medicine, 3))
        with self.assertRaisesRegex(UserError, "3 needed, 2 left"), self.cr.savepoint():
            self.bills(bill).confirm_bill()
        self.env.invalidate_all()
        self.assertEqual((self.left(lot), self.bills(bill).get_bill()['state']), (2, 'draft'))

    def test_payments(self):
        bill = self.shop_bill((self.grooming, 1))
        with self.assertRaisesRegex(UserError, "Confirm the bill"):
            self.bills(bill).pay('cash')
        self.bills(bill).confirm_bill()
        for amount, message in ((1770.01, "still due"), (0, "more than zero"), (-5, "more than zero")):
            with self.assertRaisesRegex(UserError, message):
                self.bills(bill).pay('cash', amount)
        with self.assertRaisesRegex(UserError, "cash, card or UPI"):
            self.bills(bill).pay('cheque')
        part = self.bills(bill).pay('cash', 770)
        self.assertEqual((part['state'], part['paid'], part['due']), ('to_pay', 770, 1000))
        full = self.bills(bill).pay('upi', reference="UPI-1")
        self.assertEqual((full['state'], full['paid'], full['due']), ('paid', 1770, 0))
        self.assertEqual([(p['method'], p['amount']) for p in full['payments']], [('cash', 770), ('upi', 1000)])
        self.assertIn("UPI-1", full['payments'][1]['reference'])
        with self.assertRaisesRegex(UserError, "already paid"):
            self.bills(bill).pay('cash', 1)

    def test_boarding_advance_then_the_rest(self):
        stay = self.stay()  # 3 nights: 2,700 + 18% = 3,186
        bill = self.bills().create_bill(boarding_ids=stay.ids)
        bill = self.bills(bill).pay_advance('upi')
        self.assertEqual((bill['state'], bill['total'], bill['paid'], bill['due']), ('advance_paid', 3186, 1593, 1593))
        with self.assertRaisesRegex(UserError, "only be taken once"):
            self.bills(bill).pay_advance('upi')
        stay.check_out += timedelta(days=1)  # one more night: 3,600 + 18% = 4,248
        bill = self.bills(bill).confirm_bill()
        self.assertEqual((bill['state'], bill['total'], bill['due']), ('to_pay', 4248, 2655))
        bill = self.bills(bill).pay('card')
        self.assertEqual((bill['state'], bill['paid'], len(bill['payments'])), ('paid', 4248, 2))

    def test_wellness_plan(self):
        self.add_batch(self.medicine, 'A', 100, 50)
        with self.assertRaisesRegex(UserError, "which pet"):
            self.bills().create_bill(owner_id=self.owner.id, items=[{'product_id': self.wellness.id}])
        self.bills(self.shop_bill((self.wellness, 1))).confirm_bill()
        today = clinic_today()
        self.assertEqual(self.dog.wellness_start, today)
        self.assertTrue(self.dog.has_wellness_plan)
        end = self.dog.wellness_end
        items = self.items(self.shop_bill((self.consultation, 1), (self.medicine, 2), (self.grooming, 1)))
        self.assertEqual([items[n]['amount'] for n in ("Vet Consultation", "Api Tablet", "Full Grooming Session")],
                         [0, 180, 1500])
        other = self.items(self.shop_bill((self.medicine, 2), pet=self.dog_2))
        self.assertEqual(other["Api Tablet"]['amount'], 200)
        order = self.env['sale.order']
        self.assertEqual([order._get_plan_discount(self.vaccine, self.dog, today, dose) for dose in (1, 2, 3)],
                         [10, 10, 100], "Only booster shots are free")
        self.bills(self.shop_bill((self.wellness, 1))).confirm_bill()
        self.assertGreater(self.dog.wellness_end, end + timedelta(days=360), "Renewing adds a year")

    def test_free_consultation_needs_no_payment(self):
        self.dog.write({'wellness_start': clinic_today(), 'wellness_end': clinic_today() + timedelta(days=9)})
        bill = self.bills(self.shop_bill((self.consultation, 1))).confirm_bill()
        self.assertEqual((bill['total'], bill['state']), (0, 'paid'))

    def test_clinic_products_are_in_rupees_with_gst(self):
        self.assertEqual(self.medicine.currency_id.name, 'INR')
        self.assertEqual(self.medicine.taxes_id.mapped('amount'), [5])
        self.assertEqual(self.boarding.taxes_id.mapped('amount'), [18])
        self.assertEqual(sorted(self.boarding.taxes_id.children_tax_ids.mapped('amount')), [9, 9])


@tagged('post_install', '-at_install')
class TestDashboardApis(ApiCase):

    def dashboard(self, *dates):
        return self.env['pashu.dashboard'].with_user(self.manager).dashboard(*dates)

    def test_dashboard_counts_real_bills(self):
        self.add_batch(self.medicine, 'A', 100, 500)
        today = str(clinic_today())
        before = self.dashboard(today, today)
        lead = self.env['crm.lead'].create({
            'name': "Call", 'type': 'opportunity', 'enquiry_source': 'call', 'partner_id': self.owner.id})
        appointment = self.book(lead_id=lead.id)
        bill = self.bills().create_bill(
            appointment_ids=appointment.ids, items=[{'product_id': self.medicine.id, 'quantity': 200}])
        self.bills(bill).confirm_bill()  # 500 + 20,000 + 5% = 21,500
        unpaid = self.dashboard(today, today)
        self.assertEqual(unpaid['income'] - before['income'], 20500)
        self.assertEqual(round(unpaid['gst'] - before['gst'], 2), 1000)
        self.assertEqual(round(unpaid['owed'] - before['owed'], 2), 21500)
        self.assertEqual(unpaid['who_owes'][0]['owner'], "Test Owner")
        self.assertEqual(unpaid['who_owes'][0]['for'], "Consultation, Medicine")
        self.assertEqual((unpaid['best_sellers'][0]['name'], unpaid['best_sellers'][0]['sold']), ("Api Tablet", 200))
        self.assertEqual(unpaid['enquiries']['paying'], before['enquiries']['paying'])
        self.bills(bill).pay('upi')
        paid = self.dashboard(today, today)
        self.assertEqual(round(paid['received'] - before['received'], 2), 21500)
        self.assertEqual(round(paid['owed'], 2), round(before['owed'], 2))
        self.assertEqual(paid['enquiries']['paying'], before['enquiries']['paying'] + 1)
        self.assertTrue(lead.stage_id.is_won)
        json.dumps(paid)

    def test_an_advance_is_received_but_not_income_yet(self):
        today = str(clinic_today())
        before = self.dashboard(today, today)
        bill = self.bills().create_bill(boarding_ids=self.stay().ids)
        self.bills(bill).pay_advance('cash')
        after = self.dashboard(today, today)
        self.assertEqual(round(after['received'] - before['received'], 2), 1593)
        self.assertEqual(after['income'], before['income'])
        self.bills(bill).confirm_bill()
        self.assertEqual(self.dashboard(today, today)['income'] - before['income'], 2700)

    def test_kennels_filled(self):
        before = self.dashboard('2031-03-01', '2031-03-10')['kennels_filled_percent']
        self.assertEqual(before, 0)
        self.stay()  # 3 of 12 kennels x 10 nights
        self.assertEqual(self.dashboard('2031-03-01', '2031-03-10')['kennels_filled_percent'], 2.5)

    def test_only_the_manager_sees_money(self):
        with self.assertRaises(AccessError):
            self.env['pashu.dashboard'].with_user(self.desk).dashboard()

    def alerts(self, user):
        return self.env['pashu.dashboard'].with_user(user).alerts()

    def test_alerts(self):
        self.add_batch(self.medicine, 'SOON', 5, 4)
        self.add_batch(self.medicine, 'OLD', -2, 50)
        self.env['stock.warehouse.orderpoint'].create({
            'product_id': self.medicine.id, 'warehouse_id': self.warehouse.id, 'trigger': 'manual',
            'company_id': self.clinic.id,
            'location_id': self.warehouse.lot_stock_id.id, 'product_min_qty': 10, 'product_max_qty': 20})
        self.env['pashu.vaccination'].create({
            'pet_id': self.dog.id, 'product_id': self.vaccine.id, 'given_on': clinic_today() - timedelta(days=30)})
        tomorrow = clinic_today() + timedelta(days=1)
        self.book(pet_id=self.dog_2.id, start=datetime.combine(tomorrow, datetime.min.time()) + timedelta(hours=14))
        alerts = self.alerts(self.manager)
        messages = [alert['message'] for alert in alerts]
        self.assertIn("Api Tablet: 4 left", messages, "Expired stock doesn't count")
        self.assertIn("Api Tablet, batch SOON: 4 left", messages)
        self.assertIn("Api Tablet, batch OLD: 50 left", messages)
        self.assertTrue(any(a['kind'] == 'vaccine' and a['level'] == 'urgent' and "Dog" in a['message'] for a in alerts))
        self.assertTrue(any(a['kind'] == 'reminder' and "Dog 2" in a['message'] for a in alerts))
        levels = [alert['level'] for alert in alerts]
        self.assertEqual(levels, sorted(levels, reverse=True), "Urgent ones come first")
        json.dumps(alerts)
        self.assertFalse({'low_stock', 'expiry'} & {alert['kind'] for alert in self.alerts(self.caretaker)})

    def test_full_kennels_alert(self):
        day = clinic_today() + timedelta(days=3)
        cats = self.env['pashu.pet'].create([
            {'name': f"Cat {n}", 'species': 'cat', 'owner_id': self.owner.id} for n in range(4)])
        for cat, kennel in zip(cats, self.env['pashu.kennel'].search([('species', '=', 'cat')])):
            if not kennel.boarding_ids.filtered(lambda s: s.check_in <= day < s.check_out):
                self.stay(pet_id=cat.id, kennel_id=kennel.id, check_in=day, check_out=day + timedelta(days=1))
        self.assertTrue([a for a in self.alerts(self.desk) if a['kind'] == 'kennel' and "Cat" in a['title']])


@tagged('post_install', '-at_install')
class TestApisOverHttp(HttpCase):
    """The same call React makes."""

    def call_api(self, model, name, *args, **kwargs):
        response = self.url_open(f'/web/dataset/call_kw/{model}/{name}', data=json.dumps({
            'jsonrpc': '2.0', 'method': 'call',
            'params': {'model': model, 'method': name, 'args': args, 'kwargs': kwargs},
        }), headers={'Content-Type': 'application/json'})
        return response.json()

    def test_call_from_the_browser(self):
        clinic = self.env['res.company']._get_clinic()
        new_test_user(self.env, 'http_desk', groups='pashumitra.group_front_desk',
                      company_id=clinic.id, company_ids=[Command.set(clinic.ids)])
        owner = self.env['res.partner'].create({'name': "Http Owner"})
        self.authenticate('http_desk', 'http_desk')
        bill = self.call_api('sale.order', 'create_bill', owner_id=owner.id, items=[
            {'product_id': self.env.ref('pashumitra.service_grooming').id}])['result']
        bill = self.call_api('sale.order', 'confirm_bill', [bill['id']])['result']
        self.assertEqual((bill['state'], bill['total']), ('to_pay', 1770))
        self.assertEqual(self.call_api('sale.order', 'pay', [bill['id']], method='upi')['result']['state'], 'paid')
        draft = self.call_api('sale.order', 'create_bill', owner_id=owner.id, items=[
            {'product_id': self.env.ref('pashumitra.service_grooming').id}])['result']
        self.assertFalse(draft['pdf_url'])
        self.assertEqual(self.url_open(f"/pashumitra/bill/{draft['id']}.pdf").status_code, 404)
        with patch.object(self.env.registry['ir.actions.report'], '_render_qweb_pdf', lambda *_args: (b'%PDF-', 'pdf')):
            pdf = self.url_open(bill['pdf_url'])
        self.assertEqual((pdf.status_code, pdf.headers['Content-Type']), (200, 'application/pdf'))
        error = self.call_api('sale.order', 'pay', [bill['id']], method='upi')['error']
        self.assertEqual(error['data']['message'], "This bill is already paid.")
        new_test_user(self.env, 'http_vet', groups='pashumitra.group_vet')
        self.authenticate('http_vet', 'http_vet')
        self.assertEqual(self.url_open(bill['pdf_url']).status_code, 403)
        self.assertIn('error', self.call_api('sale.order', '_confirm_bill', [bill['id']], clinic_today().isoformat()))
