from datetime import date, datetime, timedelta

from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Command
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestClinic(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.consultation = cls.env.ref('pashumitra.service_consultation')
        cls.grooming = cls.env.ref('pashumitra.service_grooming')
        cls.room_1, cls.room_2, cls.bay = (cls.env.ref(f'pashumitra.room_{room}') for room in (
            'consultation_1', 'consultation_2', 'grooming'))
        cls.dog_kennel, cls.cat_kennel = cls.env.ref('pashumitra.kennel_d8'), cls.env.ref('pashumitra.kennel_c4')
        cls.vet, cls.vet_2, cls.groomer, cls.senior = cls.env['hr.employee'].create([
            {'name': "Test Vet", 'clinic_role': 'vet'},
            {'name': "Test Vet 2", 'clinic_role': 'vet'},
            {'name': "Test Groomer", 'clinic_role': 'groomer'},
            {'name': "Test Senior", 'clinic_role': 'groomer', 'is_senior': True},
        ])
        cls.owner = cls.env['res.partner'].create({'name': "Test Owner"})
        cls.dog, cls.dog_2, cls.cat = cls.env['pashu.pet'].create([
            {'name': "Dog", 'species': 'dog', 'owner_id': cls.owner.id},
            {'name': "Dog 2", 'species': 'dog', 'owner_id': cls.owner.id},
            {'name': "Cat", 'species': 'cat', 'owner_id': cls.owner.id, 'temperament': 'anxious'},
        ])
        cls.medicine, cls.vaccine = cls.env['product.product'].create([
            {'name': "Test Tablet", 'clinic_type': 'medicine'},
            {'name': "Test Vaccine", 'clinic_type': 'vaccine', 'vaccine_species': 'dog', 'series_doses': 2},
        ])
        cls.ten_am = datetime(2031, 3, 3, 4, 30)  # a Monday, 10:00 AM in India

    def book(self, **vals):
        return self.env['pashu.appointment'].create({
            'pet_id': self.dog.id, 'service_id': self.consultation.id, 'staff_id': self.vet.id,
            'room_id': self.room_1.id, 'start': self.ten_am, **vals})

    def stay(self, **vals):
        return self.env['pashu.boarding'].create({
            'pet_id': self.dog.id, 'kennel_id': self.dog_kennel.id,
            'check_in': date(2031, 3, 3), 'check_out': date(2031, 3, 6), **vals})

    def assertBlocked(self, constraint, function, *args, **kwargs):
        """PostgreSQL itself must refuse this."""
        with self.assertRaises(IntegrityError) as error, mute_logger('odoo.sql_db'), self.cr.savepoint():
            function(*args, **kwargs)
            self.env.flush_all()
        self.assertEqual(error.exception.diag.constraint_name, constraint)

    # ---- Appointments ----

    def test_appointment_ends_after_the_service_duration(self):
        appointment = self.book()
        self.assertEqual(appointment.stop, self.ten_am + timedelta(minutes=20))
        self.assertTrue(appointment.name.startswith('APT/'))

    def test_double_booking_is_blocked(self):
        self.book()
        later = self.ten_am + timedelta(minutes=10)
        other = {'pet_id': self.dog_2.id, 'start': later}
        self.assertBlocked('pashu_appointment_staff_busy', self.book, **other, room_id=self.room_2.id)
        self.assertBlocked('pashu_appointment_room_busy', self.book, **other, staff_id=self.vet_2.id)
        self.assertBlocked(
            'pashu_appointment_pet_busy', self.book, start=later, staff_id=self.vet_2.id, room_id=self.room_2.id)

    def test_back_to_back_and_cancelled_slots_are_free(self):
        first = self.book()
        self.book(pet_id=self.dog_2.id, start=first.stop)
        first.action_cancel()
        self.book(pet_id=self.cat.id, room_id=self.room_2.id)  # the cancelled slot is free
        self.assertBlocked('pashu_appointment_staff_busy', first.action_rebook)

    def test_groomers_share_the_bay(self):
        grooming = {'service_id': self.grooming.id, 'room_id': self.bay.id}
        self.book(**grooming, staff_id=self.groomer.id)
        self.book(**grooming, staff_id=self.senior.id, pet_id=self.cat.id)

    def test_only_a_senior_grooms_an_anxious_pet(self):
        with self.assertRaisesRegex(ValidationError, "senior groomer"):
            self.book(service_id=self.grooming.id, room_id=self.bay.id, staff_id=self.groomer.id, pet_id=self.cat.id)

    def test_wrong_staff_room_and_service(self):
        with self.assertRaisesRegex(ValidationError, "can't do this service"):
            self.book(staff_id=self.groomer.id)
        with self.assertRaisesRegex(ValidationError, "can't be used"):
            self.book(room_id=self.bay.id)
        with self.assertRaisesRegex(ValidationError, "not booked by time slot"):
            self.book(service_id=self.env.ref('pashumitra.service_boarding').id)

    def test_opening_hours(self):
        self.book(start=datetime(2031, 3, 3, 3, 30))    # 9:00 AM
        self.book(start=datetime(2031, 3, 3, 14, 10))   # 7:40 PM, ends at 8:00 PM
        for start in (datetime(2031, 3, 4, 3, 29), datetime(2031, 3, 4, 14, 11), datetime(2031, 3, 4, 20, 0)):
            with self.assertRaisesRegex(ValidationError, "9 AM and 8 PM"):
                self.book(start=start)

    def take_leave(self, unit, **vals):
        leave_type = self.env.ref('hr_work_entry.generic_work_entry_type_sick_leave').copy({
            'name': f"Test {unit}", 'code': f"TEST{unit}", 'request_unit': unit})
        leave = self.env['hr.leave'].create({
            'employee_id': self.vet.id, 'work_entry_type_id': leave_type.id,
            'request_date_from': self.ten_am.date(), 'request_date_to': self.ten_am.date(), **vals})
        if leave.state != 'validate':
            leave.action_approve()
        self.assertEqual(leave.state, 'validate')

    def test_staff_on_leave_all_day(self):
        self.take_leave('day')
        for start in (datetime(2031, 3, 3, 3, 30), self.ten_am, datetime(2031, 3, 3, 14, 10)):  # 9 AM to 7:40 PM
            with self.assertRaisesRegex(ValidationError, "on leave"):
                self.book(start=start)
        self.book(staff_id=self.vet_2.id)
        self.book(start=self.ten_am + timedelta(days=1))

    def test_staff_on_leave_for_the_morning(self):
        self.take_leave('half_day', request_date_from_period='am', request_date_to_period='am')
        with self.assertRaisesRegex(ValidationError, "on leave"):
            self.book()
        self.book(start=datetime(2031, 3, 3, 8, 30))  # 2:00 PM

    def test_booking_again_checks_leave(self):
        appointment = self.book()
        self.take_leave('day')
        appointment.action_cancel()
        with self.assertRaisesRegex(ValidationError, "on leave"), self.cr.savepoint():
            appointment.action_rebook()

    def test_status_steps(self):
        appointment = self.book()
        appointment.action_check_in()
        appointment.action_complete()
        with self.assertRaises(UserError):
            appointment.action_cancel()

    # ---- Vet visits ----

    def test_visit_saves_medicines_and_vaccines_together(self):
        appointment = self.book()
        visit = self.env['pashu.visit'].create({
            'appointment_id': appointment.id, 'diagnosis': "Healthy", 'weight_kg': 12.5,
            'prescription_ids': [Command.create({'product_id': self.medicine.id, 'dosage': "1 a day", 'quantity': 5})],
            'vaccination_ids': [Command.create({'product_id': self.vaccine.id})],
        })
        self.assertEqual((visit.pet_id, visit.vet_id), (self.dog, self.vet))
        self.assertEqual(visit.vaccination_ids.pet_id, self.dog)
        self.assertEqual(appointment.state, 'completed')
        self.assertEqual(self.dog.weight_kg, 12.5)
        self.assertBlocked('pashu_visit_appointment_unique', self.env['pashu.visit'].create, {
            'appointment_id': appointment.id, 'diagnosis': "Again"})

    def test_an_older_visit_does_not_change_the_weight(self):
        visit = {'pet_id': self.dog.id, 'vet_id': self.vet.id, 'diagnosis': "Healthy"}
        self.env['pashu.visit'].create({**visit, 'weight_kg': 20})
        self.env['pashu.visit'].create({**visit, 'weight_kg': 10, 'visited_at': datetime(2020, 1, 1)})
        self.assertEqual(self.dog.weight_kg, 20)

    def test_vaccine_schedule(self):
        doses = self.env['pashu.vaccination']
        for given_on in (date(2026, 1, 1), date(2026, 1, 22)):
            doses += doses.create({'pet_id': self.dog.id, 'product_id': self.vaccine.id, 'given_on': given_on})
        self.assertEqual(doses.mapped('dose_no'), [1, 2])
        self.assertEqual(doses.mapped('next_due_on'), [date(2026, 1, 22), date(2027, 1, 22)])
        self.assertEqual(doses.mapped('is_latest'), [False, True])
        doses[1].unlink()
        self.assertTrue(doses[0].is_latest)
        with self.assertRaisesRegex(ValidationError, "not for cats"):
            doses.create({'pet_id': self.cat.id, 'product_id': self.vaccine.id})

    # ---- Boarding ----

    def test_kennel_rules(self):
        self.stay()
        self.assertBlocked('pashu_boarding_kennel_taken', self.stay, pet_id=self.dog_2.id)
        self.assertBlocked(
            'pashu_boarding_pet_already_staying', self.stay, kennel_id=self.env.ref('pashumitra.kennel_d7').id)
        self.stay(pet_id=self.dog_2.id, check_in=date(2031, 3, 6), check_out=date(2031, 3, 7))
        with self.assertRaisesRegex(ValidationError, "is for cats"):
            self.stay(kennel_id=self.cat_kennel.id, check_in=date(2031, 4, 1), check_out=date(2031, 4, 2))

    def test_care_checklist(self):
        stay = self.stay(diet="Rice", medication="Tablet")
        self.assertEqual((stay.nights, len(stay.task_ids)), (3, 18))
        first_walk = stay.task_ids.sorted('due_at')[0]
        self.assertEqual(first_walk.due_at, datetime(2031, 3, 3, 11, 30))  # 5:00 PM in India
        first_walk.action_done()
        self.assertEqual(first_walk.done_by_id, self.env.user)
        stay.check_out = date(2031, 3, 5)
        self.assertEqual(len(stay.task_ids), 12)
        self.assertIn(first_walk, stay.task_ids)
        stay.action_cancel()
        self.assertEqual(stay.task_ids, first_walk)

    # ---- How tables are connected ----

    def test_delete_rules(self):
        appointment = self.book()
        visit = self.env['pashu.visit'].create({
            'appointment_id': appointment.id, 'diagnosis': "Healthy",
            'prescription_ids': [Command.create({'product_id': self.medicine.id, 'dosage': "1 a day"})]})
        prescription = visit.prescription_ids
        self.env.flush_all()
        for record in (self.owner, self.dog, self.vet, self.room_1, appointment, self.medicine):
            with self.assertRaises((IntegrityError, UserError)), mute_logger('odoo.sql_db'), self.cr.savepoint():
                record.unlink()
        visit.unlink()
        self.assertFalse(prescription.exists())

    # ---- Roles ----

    def test_roles(self):
        users = {role: new_test_user(self.env, f'test_{role}', groups=f'pashumitra.group_{role}')
                 for role in ('front_desk', 'vet', 'groomer', 'caretaker')}
        vals = {'pet_id': self.dog.id, 'service_id': self.consultation.id, 'staff_id': self.vet.id,
                'room_id': self.room_1.id, 'start': self.ten_am}
        appointment = self.env['pashu.appointment'].with_user(users['front_desk']).create(vals)
        self.assertEqual(appointment.staff_id.display_name, "Test Vet")
        for role in ('groomer', 'caretaker'):
            with self.assertRaises(AccessError):
                self.env['pashu.appointment'].with_user(users[role]).create(vals)
            with self.assertRaises(AccessError):
                self.env['pashu.visit'].with_user(users[role]).search([])
        with self.assertRaises(AccessError):
            self.env['pashu.visit'].with_user(users['front_desk']).create({
                'appointment_id': appointment.id, 'diagnosis': "Healthy"})
        self.env['pashu.visit'].with_user(users['vet']).create({
            'appointment_id': appointment.id, 'diagnosis': "Healthy", 'weight_kg': 11})
        self.assertEqual(self.dog.weight_kg, 11)

        stay = self.env['pashu.boarding'].with_user(users['front_desk']).create({
            'pet_id': self.dog.id, 'kennel_id': self.dog_kennel.id,
            'check_in': date(2031, 3, 3), 'check_out': date(2031, 3, 4)})
        with self.assertRaises(AccessError):
            stay.task_ids[0].action_done()
        stay.task_ids[0].with_user(users['caretaker']).action_done()
        self.assertEqual(stay.task_ids[0].done_by_id, users['caretaker'])

    def test_staff_can_choose_a_vet_without_hr_access(self):
        user = new_test_user(self.env, 'test_desk', groups='pashumitra.group_front_desk')
        found = self.env['hr.employee'].with_user(user).search([('clinic_role', '=', 'vet')])
        self.assertIn(self.vet.id, found.ids)
        self.assertNotIn(self.groomer.id, found.ids)
