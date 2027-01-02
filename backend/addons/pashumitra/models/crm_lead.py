from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import SPECIES, TEMPERAMENTS


class CrmLead(models.Model):
    """An enquiry. The pet's details are kept here until the enquiry becomes a pet record."""
    _inherit = 'crm.lead'

    enquiry_source = fields.Selection([('call', 'Call'), ('walk_in', 'Walk-in'), ('whatsapp', 'WhatsApp')])
    pet_id = fields.Many2one('pashu.pet', index='btree_not_null', ondelete='set null')
    pet_name = fields.Char()
    pet_species = fields.Selection(SPECIES)
    pet_breed = fields.Char()
    pet_birth_date = fields.Date()
    pet_weight_kg = fields.Float('Pet Weight (kg)', digits=(5, 2))
    pet_allergies = fields.Char()
    pet_temperament = fields.Selection(TEMPERAMENTS, default='calm')
    clinic_service_id = fields.Many2one(
        'product.product', 'Service Wanted', index='btree_not_null', ondelete='set null',
        domain="[('clinic_type', 'in', ['consultation', 'grooming', 'boarding', 'wellness_plan', 'puppy_pack'])]")

    @api.model_create_multi
    def create(self, vals_list):
        """Enquiries belong to the clinic's company, so that their bills can link to them."""
        for vals in vals_list:
            if vals.get('enquiry_source') and not vals.get('company_id'):
                vals['company_id'] = self.env['res.company']._get_clinic().id
        return super().create(vals_list)

    def convert(self):
        """API: turn this enquiry into an owner and a pet, without typing anything again.

        An owner who already has this phone number is used again, and so is their pet with the
        same name. Calling it twice returns the same owner and pet.
        """
        self.ensure_one()
        self.check_access('write')
        is_new_owner = is_new_pet = False
        owner, pet = self.pet_id.owner_id or self.partner_id, self.pet_id
        if not pet:
            if not self.pet_name or not self.pet_species:
                raise UserError(self.env._("Add the pet's name, and whether it is a dog or a cat."))
            owner = owner or self._find_owner_by_phone()
            if not owner:
                name = self.contact_name or self.partner_name
                if not name or not self.phone:
                    raise UserError(self.env._("Add the owner's name and phone number."))
                owner = self.env['res.partner'].create({
                    'name': name, 'phone': self.phone, 'email': self.email_from})
                is_new_owner = True
            pet = self.env['pashu.pet'].search([
                ('owner_id', '=', owner.id), ('name', '=ilike', self.pet_name.strip()),
                ('species', '=', self.pet_species)], limit=1)
            if not pet:
                pet = self.env['pashu.pet'].create({
                    'owner_id': owner.id,
                    'name': self.pet_name.strip(),
                    'species': self.pet_species,
                    'breed': self.pet_breed,
                    'birth_date': self.pet_birth_date,
                    'weight_kg': self.pet_weight_kg,
                    'allergies': self.pet_allergies,
                    'temperament': self.pet_temperament or 'calm',
                })
                is_new_pet = True
            self.write({'partner_id': owner.id, 'pet_id': pet.id})
        return {
            'lead_id': self.id,
            'owner_id': owner.id,
            'owner_name': owner.name,
            'pet_id': pet.id,
            'pet_name': pet.name,
            'service_id': self.clinic_service_id.id,
            'service_type': self.clinic_service_id.clinic_type,
            'is_new_owner': is_new_owner,
            'is_new_pet': is_new_pet,
        }

    def _find_owner_by_phone(self):
        """Compare the last 10 digits, so "+91 90000 00001" and "9000000001" are the same number."""
        Partner = self.env['res.partner']
        digits = ''.join(filter(str.isdigit, self.phone or ''))[-10:]
        if len(digits) < 10:
            return Partner
        self.env['res.partner'].flush_model(['phone', 'active'])
        self.env.cr.execute("""
            SELECT id FROM res_partner
             WHERE active AND right(regexp_replace(phone, '[^0-9]', '', 'g'), 10) = %s""", [digits])
        owners = Partner.search([('id', 'in', [row[0] for row in self.env.cr.fetchall()])], order='id')
        return owners.filtered('pet_ids')[:1] or owners[:1]
