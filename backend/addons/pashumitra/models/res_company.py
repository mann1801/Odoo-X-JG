from odoo import api, models
from odoo.tools import file_open
from odoo.tools.binary import BinaryBytes

# How owners pay -> the journal that records it: (code, name, type)
PAYMENT_JOURNALS = {
    'cash': ('CASH', 'Cash', 'cash'),
    'card': ('CARD', 'Card', 'bank'),
    'upi': ('UPI', 'UPI', 'bank'),
}
# Odoo's Indian taxes. These rates are examples: confirm them with an accountant.
GST_FOR_TYPE = {
    'consultation': 'exempt_sale',
    'medicine': 'sgst_sale_5',
    'vaccine': 'sgst_sale_5',
    'food': 'sgst_sale_18',
    'grooming': 'sgst_sale_18',
    'boarding': 'sgst_sale_18',
    'wellness_plan': 'sgst_sale_18',
    'puppy_pack': 'sgst_sale_18',
}


class ResCompany(models.Model):
    _inherit = 'res.company'

    @api.model
    def _get_clinic(self):
        """The company that bills in rupees. Everything to do with money and stock belongs to it."""
        return self.env.ref('pashumitra.company_clinic').sudo()

    @api.model
    def _set_up_clinic(self):
        """Prepare GST, payments, stock and staff. Safe to run again on every update."""
        clinic = self._get_clinic().with_company(self._get_clinic())
        if not clinic.chart_template:
            self.env['account.chart.template'].with_company(clinic).try_loading('in', clinic)
        for xmlid in set(GST_FOR_TYPE.values()):
            tax = clinic._get_gst(xmlid)
            (tax | tax.children_tax_ids).active = True  # a GST tax is a pair: CGST and SGST
        clinic._set_up_payment_journals()
        clinic._set_up_warehouse()
        if clinic.uses_default_logo:  # bills would say "Your logo"
            with file_open('pashumitra/static/description/icon.png', 'rb') as logo:
                clinic.logo = BinaryBytes(logo.read(), filename='logo.png')
        # Bills would show 2 January as 01/02/2027 otherwise
        self.env['res.lang'].sudo().search([('date_format', '=', '%m/%d/%Y')]).date_format = '%d/%m/%Y'
        # Odoo loads its own styles when it makes a PDF, and inside Docker it can only reach itself here
        settings = self.env['ir.config_parameter'].sudo()
        if not settings.get_str('report.url'):
            settings.set_str('report.url', 'http://localhost:8069')

        self.env.ref('pashumitra.group_staff').sudo().all_user_ids._join_clinic()
        staff = self.env['hr.employee'].sudo().search([
            ('clinic_role', '!=', False), ('company_id', '!=', clinic.id)])
        if staff:
            staff.write({'company_id': clinic.id, 'resource_calendar_id': clinic.resource_calendar_id.id})
        # Odoo made their contacts in the old company. The manager can't open the staff without this.
        self.env['hr.employee'].sudo().search([('clinic_role', '!=', False)]).work_contact_id.filtered(
            lambda contact: contact.company_id and contact.company_id != clinic and not contact.user_ids
        ).company_id = clinic
        self.env['crm.lead'].sudo().search([
            ('enquiry_source', '!=', False), ('company_id', '!=', clinic.id)]).company_id = clinic
        self.env['product.template'].sudo().with_context(active_test=False).search([
            ('clinic_type', '!=', False)])._set_up_for_clinic()

    def _get_gst(self, xmlid):
        return self.env['account.chart.template'].with_company(self).ref(xmlid).with_context(active_test=False)

    def _get_payment_journal(self, method):
        return self.env['account.journal'].sudo().search([
            ('company_id', '=', self.id), ('code', '=', PAYMENT_JOURNALS[method][0])], limit=1)

    def _set_up_payment_journals(self):
        for method, (code, name, kind) in PAYMENT_JOURNALS.items():
            if self._get_payment_journal(method):
                continue
            journal = self.env['account.journal'].create({
                'name': name, 'code': code, 'type': kind, 'company_id': self.id})
            # Money goes straight to this account, so a bill is paid as soon as the payment is saved.
            journal.inbound_payment_method_line_ids.payment_account_id = journal.default_account_id

    def _get_warehouse(self):
        return self.env['stock.warehouse'].sudo().search([('company_id', '=', self.id)], limit=1)

    def _set_up_warehouse(self):
        warehouse = self._get_warehouse() or self.env['stock.warehouse'].create({
            'name': self.name, 'code': 'PM', 'company_id': self.id, 'partner_id': self.partner_id.id})
        # FEFO: the batch that expires first is used first.
        warehouse.lot_stock_id.removal_strategy_id = self.env.ref('product_expiry.removal_fefo')
