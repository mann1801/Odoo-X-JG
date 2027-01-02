import json

from odoo.tests import HttpCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestApp(HttpCase):

    def test_logged_in_user_sees_the_app(self):
        self.authenticate('admin', 'admin')
        response = self.url_open('/pashumitra')
        self.assertEqual(response.status_code, 200)
        self.assertIn('PashuMitra', response.text)

    def test_visitor_sees_the_login_screen_but_no_data(self):
        self.assertEqual(self.url_open('/pashumitra', allow_redirects=False).status_code, 200)
        session = self.call('/pashumitra/session')['result']
        self.assertEqual(session, {'db': self.env.cr.dbname, 'user': False})
        for model, method in (('pashu.app', 'options'), ('pashu.pet', 'search'), ('crm.lead', 'find_enquiries')):
            answer = self.call(f'/web/dataset/call_kw/{model}/{method}', model=model, method=method, args=[], kwargs={})
            self.assertEqual(answer['error']['code'], 100, "React shows the login screen for this code")

    def test_login_shows_the_role(self):
        new_test_user(self.env, 'app_vet_user', groups='pashumitra.group_vet', name="Vet User")
        login = self.call('/web/session/authenticate', db=self.env.cr.dbname, login='app_vet_user', password='app_vet_user')
        self.assertTrue(login['result']['uid'])
        user = self.call('/pashumitra/session')['result']['user']
        self.assertEqual((user['name'], user['roles'], user['role_name']), ("Vet User", ['vet'], "Vet"))
        self.call('/web/session/destroy')
        self.assertFalse(self.call('/pashumitra/session')['result']['user'])

    def call(self, path, **params):
        return self.url_open(path, data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params}),
                             headers={'Content-Type': 'application/json'}).json()
