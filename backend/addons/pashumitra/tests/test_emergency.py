import json
from datetime import timedelta

from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .test_api import ApiCase


@tagged('post_install', '-at_install')
@freeze_time('2031-03-03 04:35:00')  # 10:05 AM in India
class TestEmergency(ApiCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner.phone = "+91 91234 56780"
        vets = cls.env['hr.employee'].search([('clinic_role', '=', 'vet')])
        (vets - cls.vet - cls.vet_2).active = False
        cls.api = cls.env['pashu.appointment'].with_user(cls.desk)

    def fill(self, vet, room, count, start=0, **vals):
        """Bookings one after the other, from 10 AM."""
        pets = self.env['pashu.pet'].create([
            {'name': f"{vet.name} {n}", 'species': 'dog', 'owner_id': self.owner.id} for n in range(count)])
        return self.env['pashu.appointment'].browse([self.book(
            pet_id=pet.id, staff_id=vet.id, room_id=room.id,
            start=self.ten_am + timedelta(minutes=20 * (start + n)), **vals).id for n, pet in enumerate(pets)])

    def test_a_free_vet_sees_it_now(self):
        self.fill(self.vet, self.room_1, 3)
        options = self.api.emergency_options(self.dog.id)
        self.assertEqual([(o['staff'], o['time'], o['is_now'], o['move']) for o in options], [
            ("Test Vet 2", "10:00 AM", True, False), ("Test Vet", "11:00 AM", False, False)])
        booked = self.api.book_emergency(options[0], self.dog.id, reason=" Cut paw ")
        appointment = self.env['pashu.appointment'].browse(booked['id'])
        self.assertEqual((appointment.state, appointment.is_emergency, appointment.reason),
                         ('checked_in', True, "Cut paw"))
        self.assertFalse(booked['moved'])

    def test_a_waiting_booking_moves(self):
        first, *rest = self.fill(self.vet, self.room_1, 3)
        self.fill(self.vet_2, self.room_2, 4, state='checked_in')
        first.state = 'checked_in'
        options = self.api.emergency_options(self.dog.id)
        option = options[0]
        self.assertEqual((option['time'], option['staff'], option['move']['id']), ("10:20 AM", "Test Vet", rest[0].id))
        self.assertEqual(option['move']['time'], "11:00 AM")
        json.dumps(options)
        booked = self.api.book_emergency(option, self.dog.id)
        self.assertEqual(rest[0].start.strftime('%H:%M'), '05:30')
        self.assertEqual((booked['moved']['pet'], booked['moved']['whatsapp']), ("Test Vet 1", '919123456780'))
        self.assertIn("from 10:20 AM to 11:00 AM", booked['moved']['message'])
        with self.assertRaisesRegex(UserError, "just changed"):
            self.api.book_emergency(option, self.dog_2.id)

    def test_an_emergency_never_moves_another(self):
        self.fill(self.vet, self.room_1, 1, is_emergency=True)
        self.fill(self.vet_2, self.room_2, 1, is_emergency=True)
        self.assertTrue(all(not o['move'] for o in self.api.emergency_options(self.dog.id)))

    def test_a_new_pet(self):
        new = {'contact_name': "Walk In", 'phone': "9988776655", 'pet_name': "Tiger", 'pet_species': 'cat'}
        option = self.api.emergency_options()[0]
        for missing in new:
            with self.subTest(missing), self.assertRaises(UserError), self.cr.savepoint():
                self.api.book_emergency(option, new_pet={**new, missing: ''})
        booked = self.api.book_emergency(option, new_pet=new, reason="Hit by a scooter")
        appointment = self.env['pashu.appointment'].browse(booked['id'])
        self.assertEqual((appointment.pet_id.name, appointment.owner_phone), ("Tiger", "+91 99887 76655"))
        self.assertEqual((appointment.lead_id.enquiry_source, appointment.lead_id.pet_id),
                         ('walk_in', appointment.pet_id))

    def test_the_vet_sees_it(self):
        self.vet.user_id = self.vet_user
        option = next(o for o in self.api.emergency_options(self.dog.id) if o['staff'] == "Test Vet")
        self.api.book_emergency(option, self.dog.id)
        day = self.env['pashu.appointment'].with_user(self.vet_user).vet_day()
        self.assertEqual([a['is_emergency'] for a in day['appointments']], [True])

    def test_closed_or_not_allowed(self):
        with freeze_time('2031-03-03 14:25:00'):  # 7:55 PM
            self.assertFalse(self.api.emergency_options(self.dog.id))
        for user in (self.vet_user, self.caretaker):
            with self.assertRaises(AccessError):
                self.env['pashu.appointment'].with_user(user).emergency_options()
            with self.assertRaises(AccessError):
                self.env['pashu.appointment'].with_user(user).book_emergency({}, self.dog.id)
