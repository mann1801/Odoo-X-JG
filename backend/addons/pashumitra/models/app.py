"""What every React screen needs: who is logged in, and what the clinic sells."""
from odoo import api, models
from odoo.exceptions import AccessError

ROLES = [  # the first one a user has is shown as their role
    ('manager', 'Clinic Manager'),
    ('front_desk', 'Front Desk'),
    ('vet', 'Vet'),
    ('groomer', 'Groomer'),
    ('caretaker', 'Caretaker'),
]


class ClinicApp(models.AbstractModel):
    _name = 'pashu.app'
    _description = 'Clinic Screens'

    @api.model
    def who_am_i(self):
        """API: the logged-in user and their roles. A manager has every staff role."""
        user = self.env.user
        roles = [role for role, _label in ROLES if user.has_group(f'pashumitra.group_{role}')]
        if user._is_portal():
            return {'id': user.id, 'name': user.name, 'roles': ['pet_parent'], 'role_name': self.env._("Pet Parent")}
        return {
            'id': user.id,
            'name': user.name,
            'roles': roles,
            'role_name': dict(ROLES)[roles[0]] if roles else False,
        }

    @api.model
    def options(self):
        """API: everything the clinic sells, with prices and stock. Screens use it to fill their lists."""
        if not self.env.su and not self.env.user.has_group('pashumitra.group_staff'):
            raise AccessError(self.env._("Only clinic staff can see this."))
        products = self.env['product.product'].sudo().search([('clinic_type', '!=', False)], order='name')
        left = {stock['product_id']: stock['left'] for stock in self.env['sale.order']._get_stock(products)}
        return [{
            'id': product.id,
            'name': product.name,
            'type': product.clinic_type,
            'price': product.list_price,
            'minutes': product.duration_min,
            'species': product.vaccine_species,
            'left': left.get(product.id, False),  # False: not a stocked item
        } for product in products]
