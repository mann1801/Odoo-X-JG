from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestApp(HttpCase):

    def test_logged_in_user_sees_the_app(self):
        self.authenticate('admin', 'admin')
        response = self.url_open('/pashumitra')
        self.assertEqual(response.status_code, 200)
        self.assertIn('PashuMitra', response.text)

    def test_visitor_is_sent_to_login(self):
        response = self.url_open('/pashumitra', allow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertIn('/web/login', response.headers['Location'])
