from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged

from .test_api import ApiCase

PASSWORD = 'test-only-login-1'


@tagged('post_install', '-at_install')
class TestStaffLogin(ApiCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.company']._set_up_clinic()  # the test staff work in the clinic's company

    def wizard(self, employee=None, user=None, **vals):
        return self.env['pashu.staff.login'].with_user(user or self.manager).create({
            'employee_id': (employee or self.vet).id, 'login': 'Asha@Check.test ', 'password': PASSWORD, **vals})

    def logs_in(self, login, password):
        user = self.env['res.users'].search([('login', '=', login)])
        try:
            user.with_user(user)._check_credentials({'type': 'password', 'password': password}, {'interactive': True})
            return True
        except AccessError:
            return False

    def test_a_vet_gets_a_login(self):
        wizard = self.wizard()
        wizard._save()
        user = self.vet.user_id
        self.assertEqual((user.login, user.name, user.company_ids), ('asha@check.test', "Test Vet", self.clinic))
        self.assertTrue(user.has_group('pashumitra.group_vet'))
        self.assertFalse(user.has_group('pashumitra.group_front_desk') or user.has_group('pashumitra.group_manager'))
        self.assertTrue(self.logs_in('asha@check.test', PASSWORD))
        self.assertFalse(wizard.password)
        self.assertEqual(user.partner_id, self.vet.work_contact_id)
        self.book()
        day = self.env['pashu.appointment'].with_user(user).vet_day('2031-03-03')
        self.assertEqual(len(day['appointments']), 1)

        again = self.env['pashu.staff.login'].with_user(self.manager).create({'employee_id': self.vet.id})
        self.assertEqual(again.login, 'asha@check.test')
        again._save()
        self.assertTrue(self.logs_in('asha@check.test', PASSWORD), "An empty password keeps the old one")
        self.wizard(login='new@check.test', password='another-test-1')._save()
        self.assertTrue(self.logs_in('new@check.test', 'another-test-1'))

    def test_a_groomer_gets_their_own_role(self):
        self.wizard(self.groomer)._save()
        self.assertTrue(self.groomer.user_id.has_group('pashumitra.group_groomer'))
        self.assertFalse(self.groomer.user_id.has_group('pashumitra.group_vet'))

    def test_refused(self):
        for vals in ({'password': 'short'}, {'login': ' '}, {'login': self.desk.login.upper()}):
            with self.subTest(vals), self.assertRaises(ValidationError), self.cr.savepoint():
                self.wizard(**vals)
        with self.assertRaisesRegex(UserError, "Enter a password"):
            self.wizard(password=False)._save()
        for user in (self.desk, self.vet_user, self.caretaker):
            with self.subTest(user.name), self.assertRaises(AccessError):
                self.wizard(user=user)
        self.vet.user_id = self.manager
        with self.assertRaisesRegex(UserError, "manager's login"):
            self.wizard()._save()
        office = self.env['hr.employee'].create({'name': "Office", 'company_id': self.clinic.id})
        with self.assertRaisesRegex(UserError, "clinic role"):
            self.wizard(office)._save()

    def test_the_manager_can_open_the_staff(self):
        other = self.env['res.company'].create({'name': "Other"})
        self.vet.work_contact_id.company_id = other
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            self.vet.work_contact_id.with_user(self.manager).read(['name'])
        self.env['res.company']._set_up_clinic()
        self.assertEqual(self.vet.work_contact_id.company_id, self.clinic)
        self.env.invalidate_all()
        Form(self.vet.with_user(self.manager))
