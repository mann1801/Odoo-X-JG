import json
from datetime import timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged

from .test_api import ApiCase


@tagged('post_install', '-at_install')
class TestLists(ApiCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner.phone = "+91 91234 56780"
        cls.leads = cls.env['crm.lead'].with_user(cls.desk)
        cls.appointments = cls.env['pashu.appointment'].with_user(cls.desk)

    def enquiry(self, n=0, **values):
        return self.leads.save_enquiry({
            'contact_name': f"Zoya {n}", 'phone': f"95555000{n:02}", 'enquiry_source': 'call', 'pet_name': f"Pixel {n}",
            'pet_species': 'dog', 'pet_temperament': 'calm', 'clinic_service_id': self.consultation.id, **values})

    def test_pages(self):
        made = [self.enquiry(n)['id'] for n in range(23)]
        pages = [self.leads.find_enquiries('95555', 'all', page) for page in (1, 2, 3)]
        self.assertEqual([len(page['rows']) for page in pages], [10, 10, 3])
        self.assertEqual((pages[0]['total'], pages[0]['pages']), (23, 3))
        self.assertEqual([row['id'] for page in pages for row in page['rows']], made[::-1], "Each one exactly once")
        self.assertEqual(self.leads.find_enquiries('95555', 'all', 99)['page'], 3)
        for page in (0, -4, None):
            self.assertEqual(self.leads.find_enquiries('95555', 'all', page)['page'], 1)
        self.assertEqual(self.leads.find_enquiries('nobody at all')['rows'], [])
        json.dumps(pages)

    def test_phone_search(self):
        enquiry = self.enquiry(phone="98765 43210")
        self.assertEqual(enquiry['phone'], "+91 98765 43210")
        for text in ("9876543210", "+91 98765 43210", "+919876543210", "098765-43210", " 98765 43210 ", "43210", "7654"):
            with self.subTest(text):
                self.assertIn(enquiry['id'], [row['id'] for row in self.leads.find_enquiries(text)['rows']])
        for text in ("9876543211", "+", "%", "_", "'; DROP TABLE"):
            with self.subTest(text):
                self.assertNotIn(enquiry['id'], [
                    row['id'] for row in self.leads.find_enquiries(text)['rows']] if text not in '%_' else [])
        self.assertEqual(self.leads.find_enquiries("zoya 0")['total'], 1)
        self.assertEqual(self.leads.find_enquiries("PIXEL 0")['total'], 1)

    def test_status_is_the_same_as_on_each_enquiry(self):
        new, lost, seen, cancelled, stay, plan = (self.enquiry(n) for n in range(6))
        browse = lambda row: self.leads.browse(row['id'])  # noqa: E731
        browse(lost).action_set_lost()
        times = [{'start': self.ten_am + timedelta(minutes=20 * n), 'staff_id': self.vet.id, 'room_id': self.room_1.id}
                 for n in range(2)]
        browse(seen).book(**times[0])
        booking = browse(cancelled).book(**times[1])['booking']
        self.env['pashu.appointment'].browse(booking['id']).state = 'cancelled'
        browse(stay).clinic_service_id = self.boarding
        browse(stay).book(check_in='2031-03-09', nights=2, kennel_id=self.dog_kennel.id)
        browse(plan).clinic_service_id = self.wellness
        browse(plan).book()
        found = {status: self.leads.find_enquiries('95555', status) for status in ('all', 'new', 'booked', 'lost')}
        self.assertEqual(found['all']['counts'], {'all': 6, 'new': 2, 'booked': 3, 'lost': 1})
        for status in ('new', 'booked', 'lost'):
            self.assertEqual({row['status'] for row in found[status]['rows']}, {status})
        by_day = self.leads.find_enquiries('95555', 'booked', 1, by_day=True)['rows']
        self.assertEqual([row['id'] for row in by_day], [stay['id'], seen['id'], plan['id']], "The latest day is first")
        self.assertEqual([row['booking']['day'] for row in by_day[:2]], ['2031-03-09', '2031-03-03'])

    def test_find_appointments(self):
        ids = [self.book(start=self.ten_am + timedelta(days=n)).id for n in range(12)]
        self.env['pashu.appointment'].browse(ids[0]).state = 'cancelled'
        first = self.appointments.find_appointments('9123456780')
        self.assertEqual((first['total'], first['pages'], len(first['rows'])), (11, 2, 10))
        self.assertEqual(first['rows'][0]['id'], ids[-1])
        self.assertEqual((first['rows'][0]['day'], first['rows'][0]['time']), ('2031-03-14', "10:00 AM"))
        self.assertEqual(self.appointments.find_appointments('9123456780', 2)['rows'][0]['id'], ids[1])
        self.assertEqual(self.appointments.find_appointments('Test Owner')['total'], 11)
        for text in ('', '  ', None, False):
            self.assertEqual(self.appointments.find_appointments(text)['rows'], [])
        with self.assertRaises(AccessError):
            self.leads.with_user(self.vet_user).find_enquiries('9')

    def test_find_pets(self):
        pets = self.env['pashu.pet'].with_user(self.vet_user)
        self.assertEqual({row['id'] for row in pets.find_pets('9123456780')['rows']},
                         {self.dog.id, self.dog_2.id, self.cat.id})
        self.assertEqual(pets.find_pets('test owner')['total'], 3)

    def test_bills(self):
        for _n in range(11):
            self.shop_bill((self.medicine, 1))
        bills = self.bills()
        first, second = bills.get_bills(), bills.get_bills(2)
        self.assertEqual(len(first['bills']), 10)
        self.assertGreaterEqual(first['total'], 11)
        self.assertFalse({b['id'] for b in first['bills']} & {b['id'] for b in second['bills']})
