"""The APIs behind the React screens, in the order a real visit uses them."""
import json
from datetime import timedelta

from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from ..models.common import clinic_today
from .test_api import ApiCase


@tagged('post_install', '-at_install')
class TestScreens(ApiCase):

    def save(self, enquiry_id=None, **values):
        return self.env['crm.lead'].with_user(self.desk).save_enquiry({
            'contact_name': "Flow Owner", 'phone': "9876501234", 'enquiry_source': 'walk_in', 'pet_name': "Flow",
            'pet_species': 'dog', 'pet_temperament': 'calm', 'clinic_service_id': self.consultation.id, **values,
        }, enquiry_id)

    def lead(self, enquiry):
        return self.env['crm.lead'].with_user(self.desk).browse(enquiry['id'])

    def slot(self, service, **options):
        day = self.env['pashu.appointment'].with_user(self.desk).free_slots(service.id, '2031-03-04', **options)
        staff = next(person for person in day['staff'] if person['slots'])
        return {'start': staff['slots'][0]['start'], 'room_id': staff['slots'][0]['room_id'], 'staff_id': staff['id']}

    def test_enquiry_to_paid_bill(self):
        self.add_batch(self.medicine, 'FLOW', 100, 50)
        self.add_batch(self.vaccine, 'FLOW-V', 100, 50)
        enquiry = self.save(notes="First visit\nVery small")
        self.assertEqual((enquiry['status'], enquiry['phone'], enquiry['notes']),
                         ('new', "+91 98765 01234", "First visit\nVery small"))
        booked = self.lead(enquiry).book(**self.slot(self.consultation))
        self.assertEqual((booked['status'], booked['booking']['kind']), ('booked', 'appointment'))
        with self.assertRaisesRegex(UserError, "already booked"):
            self.lead(enquiry).book(**self.slot(self.consultation))
        appointment = self.env['pashu.appointment'].browse(booked['booking']['id'])

        Visit = self.env['pashu.visit'].with_user(self.vet_user)
        screen = Visit.open_visit(appointment.id)
        self.assertEqual((screen['visit'], screen['can_write'], screen['card']['name']), (False, True, "Flow"))
        vaccine = next(v for v in screen['vaccines'] if v['id'] == self.vaccine.id)
        self.assertEqual((vaccine['dose'], vaccine['left']), ("Dose 1 of 2", 50))
        notes = {'symptoms': "None", 'diagnosis': "Healthy", 'weight_kg': 4, 'vaccine_ids': [self.vaccine.id],
                 'medicines': [{'product_id': self.medicine.id, 'dosage': "1 a day", 'quantity': 2}]}
        saved = Visit.save_visit(appointment.id, notes)
        self.assertEqual((saved['appointment']['state'], saved['card']['weight_kg']), ('completed', 4))
        self.assertEqual(saved['card']['next_vaccine']['due_on'], vaccine['next_due_on'])
        json.dumps(saved)

        bills = self.bills().get_bills()
        row = next(row for row in bills['to_bill'] if row['owner'] == "Flow Owner")
        self.assertEqual(row['appointment_ids'], appointment.ids)
        bill = self.bills().create_bill(row['appointment_ids'], row['boarding_ids'])
        self.assertEqual(bill['before_gst'], 500 + 200 + 400)

        # the vet adds medicine afterwards: the draft bill follows, without a second vaccine dose
        notes['medicines'][0]['quantity'] = 5
        Visit.save_visit(appointment.id, notes)
        self.assertEqual(len(appointment.visit_ids.vaccination_ids), 1)
        bill = self.bills(bill).get_bill()
        self.assertEqual((bill['before_gst'], len(self.items(bill))), (500 + 500 + 400, 3))
        bill = self.bills(bill).confirm_bill()
        with self.assertRaisesRegex(UserError, "can't be changed"):
            Visit.save_visit(appointment.id, notes)
        self.assertEqual(self.bills(bill).pay('upi')['state'], 'paid')
        bills = self.bills().get_bills()
        self.assertFalse([row for row in bills['to_bill'] if row['owner'] == "Flow Owner"])
        summary = next(row for row in bills['bills'] if row['id'] == bill['id'])
        self.assertEqual((summary['state'], summary['due'], summary['pets']), ('paid', 0, "Flow"))
        self.assertTrue(self.env['crm.lead'].browse(enquiry['id']).stage_id.is_won)
        listed = next(row for row in self.env['crm.lead'].with_user(self.desk).find_enquiries()['rows'] if row['id'] == enquiry['id'])
        self.assertEqual(listed['booking']['bill_id'], bill['id'])
        json.dumps([bills, listed])

    def test_each_day_is_its_own_bill(self):
        """An old visit that was never billed must not end up on today's bill."""
        today = self.ten_am.replace(year=clinic_today().year, month=clinic_today().month, day=clinic_today().day)
        appointments = self.book(start=today) | self.book(start=today - timedelta(days=3))
        appointments |= self.book(pet_id=self.dog_2.id, start=today, staff_id=self.vet_2.id, room_id=self.room_2.id)
        self.dog_2.owner_id = self.dog.owner_id
        appointments.action_complete()
        rows = [row for row in self.bills().get_bills()['to_bill'] if row['owner'] == self.dog.owner_id.name]
        self.assertEqual(sorted(len(row['appointment_ids']) for row in rows), [1, 2])

    def test_enquiry_to_boarding(self):
        enquiry = self.save(clinic_service_id=self.boarding.id)
        with self.assertRaisesRegex(UserError, "Choose the dates"), self.cr.savepoint():
            self.lead(enquiry).book()
        self.env.invalidate_all()
        self.assertFalse(self.lead(enquiry).pet_id, "All or nothing: no half-made pet")
        booked = self.lead(enquiry).book(
            check_in='2031-04-01', nights=2, kennel_id=self.dog_kennel.id, diet="Rice", medication="Drops")
        self.assertEqual((booked['booking']['kind'], booked['booking']['with']), ('stay', self.dog_kennel.name))
        stay = self.env['pashu.boarding'].with_user(self.caretaker).browse(booked['booking']['id']).get_stay()
        self.assertEqual((stay['nights'], stay['check_out'], len(stay['tasks'])), (2, '2031-04-03', 12))
        self.assertEqual(stay['tasks'][0]['time'], "5:00 PM")
        json.dumps(stay)
        bill = self.bills().create_bill(boarding_ids=[stay['id']])
        self.assertTrue(bill['has_stay'])

    def test_enquiry_for_a_plan_goes_to_a_bill(self):
        booked = self.lead(self.save(clinic_service_id=self.wellness.id)).book()
        self.assertEqual((booked['status'], booked['booking']['kind']), ('booked', 'bill'))
        self.assertEqual(self.bills({'id': booked['booking']['bill_id']}).get_bill()['before_gst'], 8000)

    def test_lost_and_reopened(self):
        enquiry = self.save()
        self.lead(enquiry).action_set_lost()
        self.assertEqual(self.lead(enquiry).get_enquiry()['status'], 'lost')
        with self.assertRaisesRegex(UserError, "Reopen"):
            self.lead(enquiry).book(**self.slot(self.consultation))
        self.lead(enquiry).action_unarchive()
        self.assertEqual(self.lead(enquiry).get_enquiry()['status'], 'new')

    def test_cancelled_booking_can_be_booked_again(self):
        enquiry = self.save()
        booked = self.lead(enquiry).book(**self.slot(self.consultation))
        self.env['pashu.appointment'].browse(booked['booking']['id']).action_cancel()
        changed = self.save(enquiry['id'], contact_name="Ignored", clinic_service_id=self.grooming.id)
        self.assertEqual((changed['status'], changed['contact_name'], changed['service']),
                         ('new', "Flow Owner", "Full Grooming Session"))
        self.assertEqual(self.lead(enquiry).book(**self.slot(self.grooming))['status'], 'booked')

    def test_enquiry_checks(self):
        with self.assertRaisesRegex(UserError, "10-digit"):
            self.save(phone="12345")
        with self.assertRaisesRegex(UserError, "how they contacted us"):
            self.save(contact_name="")
        with self.assertRaises(AccessError):
            self.env['crm.lead'].with_user(self.vet_user).find_enquiries()

    def test_anxious_pet_from_an_enquiry_needs_a_senior(self):
        slot = self.slot(self.grooming, temperament='anxious')
        self.assertTrue(self.env['hr.employee'].browse(slot['staff_id']).is_senior)

    def test_a_vet_sees_only_their_own_day(self):
        self.book()
        self.book(pet_id=self.dog_2.id, staff_id=self.vet_2.id, room_id=self.room_2.id)
        self.vet.user_id = self.vet_user
        Appointment = self.env['pashu.appointment']
        self.assertEqual([a['staff'] for a in Appointment.with_user(self.vet_user).vet_day('2031-03-03')['appointments']],
                         ["Test Vet"])
        self.assertEqual(len(Appointment.with_user(self.desk).vet_day('2031-03-03')['appointments']), 2)
        self.assertEqual(Appointment.with_user(self.vet_user).vet_day()['day'], '2031-03-03', "The next day with pets")

    def test_who_can_open_what(self):
        appointment = self.book()
        with self.assertRaises(AccessError):
            self.env['pashu.visit'].with_user(self.caretaker).open_visit(appointment.id)
        with self.assertRaises(AccessError):
            self.env['pashu.visit'].with_user(self.desk).save_visit(appointment.id, {'diagnosis': "x"})
        with self.assertRaises(AccessError):
            self.env['sale.order'].with_user(self.vet_user).get_bills()
        App = self.env['pashu.app']
        with self.assertRaises(AccessError):
            App.with_user(new_test_user(self.env, 'screens_outsider')).options()
        self.assertEqual(App.with_user(self.manager).who_am_i()['role_name'], "Clinic Manager")
        self.assertEqual(len(App.with_user(self.manager).who_am_i()['roles']), 5)
        options = {product['id']: product for product in App.with_user(self.caretaker).options()}
        self.assertEqual((options[self.medicine.id]['left'], options[self.consultation.id]['left']), (0, False))
        self.assertEqual(options[self.consultation.id]['minutes'], 20)
