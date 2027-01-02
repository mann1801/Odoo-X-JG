// Labels and form values shared by the enquiry screens
export const SOURCES = { call: 'Call', walk_in: 'Walk-in', whatsapp: 'WhatsApp' }
export const STATUSES = { new: 'New', booked: 'Converted', lost: 'Lost' }
export const ENQUIRY_SERVICES = ['consultation', 'grooming', 'boarding', 'wellness_plan', 'puppy_pack']

export const emptyEnquiry = {
  contact_name: '',
  phone: '',
  pet_name: '',
  pet_species: '',
  pet_breed: '',
  pet_birth_date: '',
  pet_weight_kg: '',
  pet_temperament: 'calm',
  pet_allergies: '',
  clinic_service_id: '',
  enquiry_source: '',
  notes: '',
}

// Odoo's answer as form values: empty is false in Odoo and '' in a form
export function toForm(enquiry) {
  const form = {}
  for (const name of Object.keys(emptyEnquiry)) form[name] = enquiry[name] || emptyEnquiry[name]
  form.phone = form.phone.replace(/\D/g, '').slice(-10)
  return form
}

export const toValues = (form) => ({
  ...form,
  contact_name: form.contact_name.trim(),
  pet_name: form.pet_name.trim(),
  pet_weight_kg: Number(form.pet_weight_kg) || 0,
  clinic_service_id: Number(form.clinic_service_id) || false,
})
