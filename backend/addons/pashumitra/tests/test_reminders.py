import base64
import json
from datetime import datetime, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged

from ..models.common import clinic_today
from .test_parent import ParentCase

PNG = ('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
PDF = base64.b64encode(b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n').decode()
SVG = base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>').decode()


@tagged('post_install', '-at_install')
class TestReminders(ParentCase):

    def at(self, days, hour=14):
        """2 PM at the clinic is 8:30 in UTC."""
        day = datetime.combine(clinic_today() + timedelta(days=days), datetime.min.time())
        return day + timedelta(hours=hour) - timedelta(hours=5, minutes=30)

    def vaccinate(self, due_in, pet=None):
        given = clinic_today() - timedelta(days=100)
        dose = self.env['pashu.vaccination'].create({
            'pet_id': (pet or self.dog).id, 'product_id': self.vaccine.id, 'given_on': given})
        dose.next_due_on = clinic_today() + timedelta(days=due_in)
        return dose

    def reminders(self, records, user=None):
        """Only these records: the demo data has reminders too."""
        kind = 'appointment' if records._name == 'pashu.appointment' else 'vaccine'
        rows = self.env['pashu.reminder'].with_user(user or self.desk).reminders()
        return [row for row in rows if row['kind'] == kind and row['id'] in records.ids]

    def test_the_day_before_an_appointment(self):
        today, tomorrow, later = (self.book(start=self.at(days, hour)) for days, hour in ((0, 19), (1, 14), (2, 9)))
        rows = self.reminders(today | tomorrow | later)
        self.assertEqual([row['id'] for row in rows], tomorrow.ids)
        self.assertEqual((rows[0]['whatsapp'], rows[0]['time']), ('919123456780', "2:00 PM"))
        self.assertIn("Dog's appointment is tomorrow", rows[0]['message'])
        json.dumps(rows)
        tomorrow.action_cancel()
        self.assertFalse(self.reminders(tomorrow))

    def test_mark_and_move(self):
        visit = self.book(start=self.at(1))
        Reminder = self.env['pashu.reminder'].with_user(self.desk)

        def has_alert():
            return any(a['kind'] == 'reminder' and a['ids'] == visit.ids
                       for a in self.env['pashu.dashboard'].with_user(self.desk).alerts())
        self.assertTrue(has_alert())
        row = next(r for r in Reminder.mark('appointment', visit.id) if r['id'] == visit.id and r['kind'] == 'appointment')
        self.assertEqual(row['reminded_on'], fields.Date.to_string(clinic_today()))
        self.assertFalse(has_alert(), "The dashboard stops asking")
        visit.start = self.at(1, 16)
        self.assertFalse(visit.reminded_at, "A moved appointment needs a new reminder")
        Reminder.mark('appointment', visit.id)
        Reminder.mark('appointment', visit.id, False)
        self.assertFalse(visit.reminded_at)
        visit.action_cancel()
        with self.assertRaises(UserError):
            Reminder.mark('appointment', visit.id)

    def test_before_a_vaccine_is_overdue(self):
        soon, overdue, later = self.vaccinate(7), self.vaccinate(-1, self.dog_2), self.vaccinate(8, self.other_dog)
        rows = {row['id']: row for row in self.reminders(soon | overdue | later)}
        self.assertEqual(set(rows), set((soon | overdue).ids))
        self.assertIn("is due on", rows[soon.id]['message'])
        self.assertIn("book a visit", rows[soon.id]['message'])
        self.assertTrue(rows[overdue.id]['is_overdue'] and "was due on" in rows[overdue.id]['message'])
        self.book(start=self.at(3))
        message = self.reminders(soon)[0]['message']
        self.assertIn("at your visit on", message)
        self.assertNotIn("book a visit", message)
        self.env['pashu.reminder'].with_user(self.desk).mark('vaccine', soon.id)
        self.assertTrue(soon.reminded_at)
        self.env['pashu.vaccination'].create({
            'pet_id': self.dog.id, 'product_id': self.vaccine.id, 'given_on': clinic_today()})
        self.assertFalse(self.reminders(soon), "The new dose was given")

    def test_a_parent_sees_their_own(self):
        self.book(start=self.at(1))
        self.book(start=self.at(1), pet_id=self.other_dog.id, staff_id=self.vet_2.id, room_id=self.room_2.id)
        self.vaccinate(3, self.dog_2)
        self.vaccinate(3, self.other_dog)
        rows = self.api().home()['reminders']
        self.assertEqual([row['pet_id'] for row in rows], [self.dog.id, self.dog_2.id])
        self.assertTrue(rows[0]['text'].startswith("Tomorrow at 2:00 PM"))
        self.assertEqual([row['can_book'] for row in rows], [False, True])

    def test_only_the_front_desk(self):
        for user in (self.vet_user, self.caretaker, self.parent):
            for function in (lambda r: r.reminders(), lambda r: r.mark('appointment', 1)):
                with self.subTest(user.name), self.assertRaises(AccessError):
                    function(self.env['pashu.reminder'].with_user(user))


@tagged('post_install', '-at_install')
class TestUploads(ParentCase, HttpCase):

    def api_pet(self, user, pet=None):
        return (pet or self.dog).with_user(user)

    def test_photo(self):
        first = self.api_pet(self.desk).save_photo(PNG)
        self.assertIn('unique=', first)
        self.assertTrue(self.dog.image_128)
        self.api_pet(self.vet_user).save_photo(PNG)
        for bad in (PDF, SVG, '', False, 'not base64!', base64.b64encode(b'hello').decode()):
            with self.subTest(bad=bad), self.assertRaises(UserError):
                self.api_pet(self.desk).save_photo(bad)

    def test_certificates(self):
        pet = self.api_pet(self.desk)
        file_id = pet.add_certificate("rabies 2026.pdf", PDF)
        self.assertEqual([d['name'] for d in pet.health_card()['documents']], ["rabies 2026.pdf"])
        self.assertEqual([d['id'] for d in self.api_pet(self.parent).health_card()['documents']], [file_id])
        with self.assertRaisesRegex(UserError, "already has this file"):
            pet.add_certificate("again.pdf", PDF)
        with self.assertRaises(UserError):
            pet.add_certificate("page.pdf", SVG)
        with self.assertRaisesRegex(UserError, "too big"):
            pet.add_certificate("big.pdf", base64.b64encode(b'%PDF-1.4' + b'0' * (10 * 1024 * 1024)).decode())
        with self.assertRaises(UserError):  # the file of another pet
            self.api_pet(self.desk, self.dog_2).remove_certificate(file_id)
        pet.remove_certificate(file_id)
        self.assertFalse(pet.health_card()['documents'])

    def test_who_can_upload(self):
        file_id = self.api_pet(self.desk).add_certificate("rabies.pdf", PDF)
        for user in (self.caretaker, self.parent):
            pet = self.api_pet(user)
            for function in (lambda p: p.save_photo(PNG), lambda p: p.add_certificate("a.png", PNG),
                             lambda p: p.remove_certificate(file_id)):
                with self.subTest(user.name), self.assertRaises(AccessError):
                    function(pet)

    def test_a_big_file_over_http(self):
        """The same way React sends it, close to the limit."""
        self.authenticate('api_front_desk', 'api_front_desk')
        content = b'%PDF-1.4\n' + b'0' * (9 * 1024 * 1024)
        answer = self.url_open('/web/dataset/call_kw/pashu.pet/add_certificate', data=json.dumps({
            'jsonrpc': '2.0', 'method': 'call', 'params': {
                'model': 'pashu.pet', 'method': 'add_certificate', 'kwargs': {},
                'args': [[self.dog.id], "scan.pdf", base64.b64encode(content).decode()]},
        }), headers={'Content-Type': 'application/json'}).json()
        self.assertNotIn('error', answer)
        url = self.api_pet(self.desk).health_card()['documents'][0]['url']
        self.assertEqual(len(self.url_open(url).content), len(content))
