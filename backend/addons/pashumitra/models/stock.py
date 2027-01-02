"""Stock limits, and the manager's notifications when a product is below or above them.

The limits are Odoo's own reordering rules. A notification is an Odoo activity on the product, so the manager
also sees it behind the clock in Odoo. It goes away by itself when the stock is back to normal.
"""
from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessError, UserError

STOCK_TYPES = ('medicine', 'vaccine', 'food')
ACTIVITY = {'low': 'pashumitra.activity_low_stock', 'high': 'pashumitra.activity_high_stock'}


class ClinicStock(models.AbstractModel):
    _name = 'pashu.stock'
    _description = 'Clinic Stock'

    @api.model
    def _get_sudo(self):
        if not self.env.su and not self.env.user.has_group('pashumitra.group_manager'):
            raise AccessError(self.env._("Only the clinic manager can see the stock."))
        return self.sudo().with_company(self.env['res.company']._get_clinic())

    @api.model
    def _get_levels(self, products=None):
        """Every product we keep in stock. Expired and reserved items don't count as left."""
        warehouse = self.env.company._get_warehouse()
        if not warehouse:
            return []  # the clinic is still being installed
        domain = [('clinic_type', 'in', STOCK_TYPES), ('is_storable', '=', True)]
        if products is not None:
            domain.append(('id', 'in', products.ids))
        rules = {rule.product_id: rule for rule in self.env['stock.warehouse.orderpoint'].search(
            [('warehouse_id', '=', warehouse.id)], order='id desc')}
        types = dict(self.env['product.product']._fields['clinic_type']._description_selection(self.env))
        rows = []
        for product in self.env['product.product'].search(domain, order='clinic_type, name'):
            rule, left = rules.get(product), product.with_context(warehouse_id=warehouse.id).free_qty
            status = 'no_limits'
            if rule:
                low, high = rule.product_min_qty, rule.product_max_qty
                status = 'low' if left <= low else 'high' if high > low and left > high else 'ok'
            rows.append({
                'id': product.id, 'name': product.name, 'type': types[product.clinic_type], 'left': left,
                'low': rule.product_min_qty if rule else False, 'high': rule.product_max_qty if rule else False,
                'status': status})
        return rows

    @api.model
    def _get_message(self, row):
        if row['status'] == 'low':
            return self.env._("%(product)s: %(left)g left", product=row['name'], left=row['left'])
        return self.env._("%(product)s: %(left)g in stock, more than your limit of %(high)g",
                          product=row['name'], left=row['left'], high=row['high'])

    @api.model
    def levels(self):
        """API: all products with what is left, the limits and a status: low, ok, high or no_limits."""
        return self._get_sudo()._get_levels()

    @api.model
    def notices(self):
        """API: only the products that are low or high now, with a message. React asks for these regularly."""
        sudo = self._get_sudo()
        return [{'product_id': row['id'], 'status': row['status'], 'message': sudo._get_message(row)}
                for row in sudo._get_levels() if row['status'] in ACTIVITY]

    @api.model
    def set_limits(self, product_id, low, high):
        """API: notify the manager at `low` or less, and above `high`. Returns the new levels."""
        sudo = self._get_sudo()
        product = sudo.env['product.product'].search([
            ('id', '=', product_id), ('clinic_type', 'in', STOCK_TYPES), ('is_storable', '=', True)])
        if not product:
            raise UserError(self.env._("We don't keep this product in stock."))
        if isinstance(low, bool) or isinstance(high, bool) or not all(isinstance(n, (int, float)) for n in (low, high)):
            raise UserError(self.env._("Enter both limits as numbers."))
        if not 0 <= low < high <= 1_000_000:
            raise UserError(self.env._("The high limit must be more than the low limit."))
        warehouse, limits = sudo.env.company._get_warehouse(), {'product_min_qty': low, 'product_max_qty': high}
        rule = sudo.env['stock.warehouse.orderpoint'].search(
            [('warehouse_id', '=', warehouse.id), ('product_id', '=', product.id)], order='id', limit=1)
        if rule:
            rule.write(limits)
        else:
            rule.create({
                **limits, 'product_id': product.id, 'warehouse_id': warehouse.id, 'company_id': warehouse.company_id.id,
                'location_id': warehouse.lot_stock_id.id, 'trigger': 'manual'})  # Odoo never orders on its own
        sudo._update_activities(product)
        return sudo._get_levels()

    @api.model
    def _update_activities(self, products=None):
        """Give each manager an activity for every low or high product, and remove the ones that are solved.

        Runs after every stock move, and once a day because batches also expire without a move.
        """
        sudo = self.sudo().with_company(self.env['res.company']._get_clinic())
        types = {status: sudo.env.ref(xmlid, raise_if_not_found=False) for status, xmlid in ACTIVITY.items()}
        if not all(types.values()):
            return  # the module is still being installed
        managers = sudo.env.ref('pashumitra.group_manager').all_user_ids.filtered(
            lambda user: user.active and user.id != SUPERUSER_ID)
        # quick_update: no emails, only the notification inside Odoo
        Activity = sudo.env['mail.activity'].with_context(mail_activity_quick_update=True)
        for row in sudo._get_levels(products):
            product = sudo.env['product.product'].browse(row['id'])
            existing = Activity.search([
                ('res_model', '=', 'product.product'), ('res_id', '=', product.id),
                ('activity_type_id', 'in', [kind.id for kind in types.values()])])
            kind = types.get(row['status'])
            current = existing.filtered(lambda a: a.activity_type_id == kind and a.user_id in managers)
            (existing - current).unlink()
            if not kind:
                continue
            summary = sudo._get_message(row)
            current.filtered(lambda a: a.summary != summary).write({'summary': summary})
            for manager in managers - current.user_id:
                product.with_context(mail_activity_quick_update=True).activity_schedule(
                    ACTIVITY[row['status']], fields.Date.context_today(sudo), summary=summary, user_id=manager.id)


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _action_done(self, *args, **kwargs):
        moves = super()._action_done(*args, **kwargs)
        products = moves.product_id.filtered('clinic_type')
        if products:
            self.env['pashu.stock']._update_activities(products)
        return moves


class StockWarehouseOrderpoint(models.Model):
    _inherit = 'stock.warehouse.orderpoint'

    @api.autovacuum
    def _unlink_processed_orderpoints(self):
        """Odoo deletes the rules it made itself once there is enough stock. The clinic's limits must stay."""
        others = self.with_context(active_test=False).search([
            ('create_uid', '=', SUPERUSER_ID), ('trigger', '=', 'manual'),
            ('product_id.clinic_type', 'not in', STOCK_TYPES)])
        if self:
            others &= self
        return super(StockWarehouseOrderpoint, others)._unlink_processed_orderpoints() if others else others
