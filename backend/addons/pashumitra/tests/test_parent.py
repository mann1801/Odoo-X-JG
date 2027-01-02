import base64
import json
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools.binary import BinaryBytes

from .test_api import ApiCase


class ParentCase(ApiCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner.phone = "+91 91234 56780"
        cls.stranger = cls.env['res.partner'].create({'name': "Other Family", 'phone': "+91 91234 56781"})
        cls.other_dog = cls.env['pashu.pet'].create({'name': "Stranger", 'species': 'dog', 'owner_id': cls.stranger.id})
        cls.invite = cls.owner.with_user(cls.desk).invite_to_app()
        cls.parent = cls.owner.user_ids
        cls.day = '2031-03-03'

    def api(self, user=None):
        return self.env['pashu.parent'].with_user(user or self.parent)

    def first_slot(self, staff=None, service=None, pet=None, day=None):
        free = self.api().free_times((pet or self.dog).id, (service or self.consultation).id, day or self.day)
        person = next(p for p in free['staff'] if not staff or p['id'] == staff.id)
        return person['id'], person['slots'][0]['start']


@tagged('post_install', '-at_install')
class TestClinicCompany(ApiCase):

    def test_a_role_brings_the_clinic_company(self):
        other = self.env['res.company'].create({'name': "Another Company"})
        user = new_test_user(self.env, 'no_role_yet', company_id=other.id, company_ids=[Command.set(other.ids)])
        self.assertNotIn(self.clinic, user.company_ids)
        lead = self.env['crm.lead'].with_user(self.desk).save_enquiry(
            {'contact_name': "New Owner", 'phone': "9876543210", 'enquiry_source': 'call'})
        user.write({'group_ids': [Command.link(self.env.ref('pashumitra.group_front_desk').id)]})
        self.assertEqual(user.company_id, self.clinic)
        self.assertEqual(user.company_ids, self.clinic | other, "They keep their other companies")
        self.assertIn(lead['id'], [row['id'] for row in self.env['crm.lead'].with_user(user).find_enquiries()['rows']])

        created = new_test_user(self.env, 'role_from_start', groups='pashumitra.group_vet',
                                company_id=other.id, company_ids=[Command.set(other.ids)])
        self.assertIn(self.clinic, created.company_ids)


@tagged('post_install', '-at_install')
class TestPetParent(ParentCase):

    def test_invitation(self):
        self.assertEqual(self.invite['login'], '9123456780')
        self.assertTrue(self.parent._is_portal())
        self.assertFalse(self.parent.has_group('pashumitra.group_staff'))
        self.owner.with_user(self.desk).invite_to_app()
        self.assertEqual(self.owner.user_ids, self.parent, "A second invitation is only a new link")
        with self.assertRaises(AccessError):
            self.owner.with_user(self.vet_user).invite_to_app()
        with self.assertRaises(AccessError):
            self.owner.with_user(self.parent).invite_to_app()

    def test_invitation_is_refused(self):
        nobody = self.env['res.partner'].create({'name': "No Pets", 'phone': "9123456782"})
        same_phone = self.env['res.partner'].create({'name': "Same Phone", 'phone': "09123456780"})
        no_phone = self.env['res.partner'].create({'name': "No Phone"})
        for owner in (same_phone, no_phone, self.manager.partner_id):  # the last one has a staff login
            self.env['pashu.pet'].create({'name': "Pet", 'species': 'dog', 'owner_id': owner.id})
        self.manager.partner_id.signup_type = False
        for owner in (nobody, same_phone, no_phone, self.manager.partner_id):
            with self.subTest(owner.name), self.assertRaises(UserError):
                owner.with_user(self.desk).invite_to_app()
        self.assertFalse(self.manager.partner_id.signup_type)
        self.parent.active = False
        with self.assertRaises(UserError):
            self.owner.with_user(self.desk).invite_to_app()

    def test_home_shows_only_the_family(self):
        self.book()
        self.book(pet_id=self.other_dog.id, staff_id=self.vet_2.id, room_id=self.room_2.id)
        home = self.api().home()
        self.assertEqual({pet['id'] for pet in home['pets']}, set(self.owner.pet_ids.ids))
        self.assertEqual([a['pet_id'] for a in home['appointments']], self.dog.ids)
        self.assertEqual((home['appointments'][0]['time'], home['appointments'][0]['can_move']), ("10:00 AM", True))

    def test_free_times_hide_other_families(self):
        self.book(pet_id=self.other_dog.id)
        free = self.api().free_times(self.dog.id, self.consultation.id, self.day)
        self.assertNotIn("Stranger", json.dumps(free))
        slots = next(p['slots'] for p in free['staff'] if p['id'] == self.vet.id)
        self.assertNotIn("10:00 AM", [slot['time'] for slot in slots])
        self.assertEqual(set(slots[0]), {'start', 'time'})

    def test_book_and_move(self):
        staff_id, start = self.first_slot(self.vet)
        booked = self.api().book(self.dog.id, self.consultation.id, start, staff_id, reason=" Limping ")
        appointment = self.env['pashu.appointment'].browse(booked['id'])
        self.assertEqual((appointment.pet_id, appointment.staff_id, appointment.reason), (self.dog, self.vet, "Limping"))
        self.assertEqual(appointment.state, 'booked')
        with self.assertRaises(UserError):  # the same time again, for the other dog
            self.api().book(self.dog_2.id, self.consultation.id, start, staff_id)
        staff_id, later = self.first_slot(self.vet_2, day='2031-03-04')
        moved = self.api().move(booked['id'], later, staff_id)
        self.assertEqual((moved['id'], moved['day'], appointment.staff_id), (booked['id'], '2031-03-04', self.vet_2))

    def test_times_that_are_not_offered_are_refused(self):
        staff_id = self.vet.id
        for start in ('2031-03-03 04:37:00', '2031-03-03 20:00:00', '2026-01-05 04:30:00'):  # odd, closed, past
            with self.subTest(start), self.assertRaises(UserError):
                self.api().book(self.dog.id, self.consultation.id, start, staff_id)
        self.dog.temperament = 'reactive'
        free = self.api().free_times(self.dog.id, self.grooming.id, self.day)
        people = self.env['hr.employee'].browse([p['id'] for p in free['staff']])
        self.assertTrue(people and all(people.mapped('is_senior')))

    def test_started_appointments_stay(self):
        appointment = self.book()
        staff_id, start = self.first_slot(self.vet_2)
        appointment.action_check_in()
        with self.assertRaises(UserError):
            self.api().move(appointment.id, start, staff_id)
        past = self.book(pet_id=self.dog_2.id, start=fields.Datetime.now().replace(
            hour=5, minute=0, second=0, microsecond=0) - timedelta(days=3))
        with self.assertRaises(UserError):
            self.api().move(past.id, start, staff_id)

    def test_other_families_are_out_of_reach(self):
        theirs = self.book(pet_id=self.other_dog.id)
        staff_id, start = self.first_slot(self.vet_2)
        for name, args in (
                ('free_times', (self.other_dog.id, self.consultation.id, self.day)),
                ('book', (self.other_dog.id, self.consultation.id, start, staff_id)),
                ('move', (theirs.id, start, staff_id))):
            with self.subTest(name), self.assertRaises(AccessError):
                getattr(self.api(), name)(*args)
        Pet = self.env['pashu.pet'].with_user(self.parent)
        self.assertEqual(set(Pet.search([]).ids), set(self.owner.pet_ids.ids))
        with self.assertRaises(AccessError):
            Pet.browse(self.other_dog.id).health_card()
        with self.assertRaises(AccessError):
            Pet.browse(self.dog.id).write({'name': "Hacked"})
        with self.assertRaises(AccessError):
            self.api(self.desk).home()

    def test_health_card_without_the_vets_notes(self):
        self.env['pashu.visit'].create({
            'appointment_id': self.book().id, 'diagnosis': "Healthy", 'notes': "Private note", 'weight_kg': 20})
        card = self.dog.with_user(self.parent).health_card()
        self.assertEqual((card['visits'][0]['diagnosis'], card['visits'][0]['notes']), ("Healthy", False))
        self.assertIn("Private note", str(self.dog.with_user(self.vet_user).health_card()['visits'][0]['notes']))

    def test_staff_apis_are_closed(self):
        appointment, stay, env = self.book(), self.stay(), self.env(user=self.parent)
        bill = self.env['sale.order'].with_user(self.desk).create_bill(appointment_ids=appointment.ids)
        appointment, stay = appointment.with_env(env), stay.with_env(env)
        bill = env['sale.order'].browse(bill['id'])
        for name, function in {
            'options': env['pashu.app'].options,
            'find_enquiries': env['crm.lead'].find_enquiries,
            'find_appointments': lambda: env['pashu.appointment'].find_appointments('9'),
            'save_enquiry': lambda: env['crm.lead'].save_enquiry(
                {'contact_name': "X", 'phone': "9999999999", 'enquiry_source': 'call'}),
            'free_slots': lambda: env['pashu.appointment'].free_slots(self.consultation.id, self.day),
            'vet_day': env['pashu.appointment'].vet_day,
            'leave_conflicts': env['pashu.appointment'].leave_conflicts,
            'check in': appointment.action_check_in,
            'cancel': appointment.action_cancel,
            'move': lambda: appointment.write({'start': self.ten_am + timedelta(days=1)}),
            'open_visit': lambda: env['pashu.visit'].open_visit(appointment.id),
            'save_visit': lambda: env['pashu.visit'].save_visit(appointment.id, {'diagnosis': "X"}),
            'free_kennels': lambda: env['pashu.kennel'].free_kennels('2031-03-03', '2031-03-05'),
            'get_stay': stay.get_stay,
            'check out': stay.action_check_out,
            'mark_done': lambda: stay.sudo().task_ids[:1].with_env(env).mark_done(),
            'dashboard': env['pashu.dashboard'].dashboard,
            'alerts': env['pashu.dashboard'].alerts,
            'get_bills': env['sale.order'].get_bills,
            'get_bill': bill.get_bill,
            'create_bill': lambda: env['sale.order'].create_bill(appointment_ids=appointment.ids),
            'add_item': lambda: bill.add_item(self.medicine.id),
            'confirm_bill': bill.confirm_bill,
            'pay': lambda: bill.pay('cash', 1),
            'pay_advance': lambda: bill.pay_advance('cash'),
        }.items():
            with self.subTest(name), self.assertRaises(AccessError):
                function()


@tagged('post_install', '-at_install')
class TestParentOverHttp(ParentCase, HttpCase):

    def post(self, path, **params):
        return self.url_open(path, data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params}),
                             headers={'Content-Type': 'application/json'}).json()

    def test_choose_a_password_then_open_the_app(self):
        photo = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
        files = self.env['ir.attachment'].create([{
            'name': f"{pet.name}.txt", 'raw': b"Vaccinated", 'res_model': 'pashu.pet', 'res_id': pet.id,
        } for pet in (self.dog, self.other_dog)])
        (self.dog | self.other_dog).image_1920 = BinaryBytes(photo, filename='pet.png')
        self.env.flush_all()

        token, password = self.invite['token'], 'parent-test-only'
        self.assertEqual(self.post('/pashumitra/invitation', token=token)['result'],
                         {'name': "Test Owner", 'login': '9123456780'})
        self.assertIn("8 characters", self.choose(token, 'short')['error']['data']['message'])
        self.assertTrue(self.choose(token, password)['result'])
        self.assertIn("already used", self.choose(token, 'another-password')['error']['data']['message'])
        login = self.post('/web/session/authenticate', db=self.env.cr.dbname, login='9123456780', password=password)
        self.assertEqual(login['result']['uid'], self.parent.id)
        user = self.post('/pashumitra/session')['result']['user']
        self.assertEqual((user['name'], user['roles']), ("Test Owner", ['pet_parent']))

        card = self.post('/web/dataset/call_kw/pashu.pet/health_card', model='pashu.pet', method='health_card',
                         args=[[self.dog.id]], kwargs={})['result']
        self.assertEqual(self.url_open(card['documents'][0]['url']).content, b"Vaccinated")
        self.assertEqual(self.url_open(card['photo_url']).headers['Content-Type'], 'image/png')
        self.assertNotEqual(self.url_open(f'/web/content/{files[1].id}?download=true').content, b"Vaccinated")
        own, other = (self.url_open(f'/web/image/pashu.pet/{pet.id}/image_512') for pet in (self.dog, self.other_dog))
        self.assertNotEqual(own.content, other.content, "Another family's photo is hidden")

    def test_links_for_staff_are_refused(self):
        partner = self.manager.partner_id
        partner.signup_prepare('reset')
        for token in (partner._generate_signup_token(), 'made-up', 'AAAA', '', False, None, 7):
            with self.subTest(token=token):
                answer = self.choose(token, 'long-enough-password')
                self.assertIn("already used", answer['error']['data']['message'])

    def choose(self, token, password):
        return self.post('/pashumitra/choose_password', token=token, password=password)
