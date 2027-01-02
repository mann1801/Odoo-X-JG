from odoo.exceptions import UserError
from odoo.http import Controller, request, route
from odoo.tools import file_open

NOT_BUILT = """<!doctype html><meta charset="utf-8"><title>PashuMitra</title>
<p style="font:16px system-ui;padding:32px">The screens are not built yet.
Run <code>npm run build</code> in the <code>frontend</code> folder, then refresh this page.</p>"""


class PashuMitra(Controller):

    @route('/pashumitra', type='http', auth='public', methods=['GET'], readonly=True)
    def app(self):
        """Show the React app. "npm run build" in frontend/ creates the files.

        Visitors see its login screen. The files hold no data: every API checks the user.
        """
        try:
            with file_open('pashumitra/static/app/index.html') as page:
                html = page.read()
        except FileNotFoundError:
            html = NOT_BUILT
        return request.make_response(html, [
            ('Content-Type', 'text/html; charset=utf-8'),
            ('Cache-Control', 'no-store'),  # a new build shows after a refresh
        ])

    @route('/pashumitra/session', type='jsonrpc', auth='public', readonly=True)
    def session(self):
        """Who is logged in, if anyone. React needs the database name to log in."""
        user = request.env.user
        return {
            'db': request.db,
            'user': False if user._is_public() else request.env['pashu.app'].who_am_i(),
        }

    @route('/pashumitra/invitation', type='jsonrpc', auth='public', readonly=True)
    def invitation(self, token):
        """Who a pet parent's invitation link is for."""
        user = request.env['res.partner']._get_invited_parent(token)
        return {'name': user.name, 'login': user.login}

    @route('/pashumitra/choose_password', type='jsonrpc', auth='public')
    def choose_password(self, token, password):
        """The pet parent chooses a password. The link stops working after this."""
        request.env['res.partner']._get_invited_parent(token)
        if not isinstance(password, str) or len(password) < 8:
            raise UserError(request.env._("Use at least 8 characters for the password."))
        request.env['res.users'].sudo().signup({'password': password}, token)
        return True

    @route('/pashumitra/bill/<int:bill_id>.pdf', type='http', auth='user', methods=['GET'])
    def bill_pdf(self, bill_id):
        """The GST invoice of a confirmed bill. The front desk can't open Odoo's accounts, so they get it here."""
        bill = request.env['sale.order'].browse(bill_id).exists()
        if not bill:
            return request.not_found()
        invoice = bill._get_bill()._get_final_invoices()[:1]
        if not invoice:
            return request.not_found()
        pdf, _kind = request.env['ir.actions.report'].sudo()._render_qweb_pdf('account.account_invoices', invoice.ids)
        name = invoice.name.replace('/', '-')
        return request.make_response(pdf, [
            ('Content-Type', 'application/pdf'),
            ('Content-Disposition', f'inline; filename="{name}.pdf"'),
        ])
