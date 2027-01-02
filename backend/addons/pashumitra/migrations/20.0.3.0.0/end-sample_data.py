from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Odoo only runs demo functions on a new install, so add the sample stock and bills here."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    if env['ir.module.module'].search([('name', '=', 'pashumitra')]).demo:
        env['pashu.sample.data']._load()
