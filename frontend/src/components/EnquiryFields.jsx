import { ENQUIRY_SERVICES, SOURCES } from '../enquiry.js'
import { today } from '../format.js'

// The fields of an enquiry. After it became a pet record, the owner and pet are locked here.
function EnquiryFields({ form, onChange, options, isLocked = false }) {
  const services = options.filter((product) => ENQUIRY_SERVICES.includes(product.type))

  function update(event) {
    const { name, value } = event.target
    onChange({ ...form, [name]: name === 'phone' ? value.replace(/\D/g, '').slice(0, 10) : value })
  }

  function field(name, label, { choices, required = false, disabled = isLocked, ...input } = {}) {
    const shared = { name, value: form[name], onChange: update, required, disabled }
    return (
      <label className="field">
        <span>
          {label}
          {required && (
            <span className="required-mark" aria-label="required">
              {' '}*
            </span>
          )}
        </span>
        {choices ? (
          <select {...shared}>
            <option value="">Choose</option>
            {choices.map(([value, text]) => (
              <option key={value} value={value}>
                {text}
              </option>
            ))}
          </select>
        ) : (
          <input type="text" maxLength={80} {...shared} {...input} />
        )}
      </label>
    )
  }

  return (
    <>
      {field('contact_name', 'Owner name', { required: true })}
      {field('phone', 'Phone number', {
        required: true,
        inputMode: 'numeric',
        pattern: '[0-9]{10}',
        title: 'Enter exactly 10 digits.',
      })}
      {field('pet_name', 'Pet name', { required: true })}
      {field('pet_species', 'Dog or cat', { required: true, choices: [['dog', 'Dog'], ['cat', 'Cat']] })}
      {field('pet_breed', 'Breed')}
      {field('pet_birth_date', 'Born (about)', { type: 'date', max: today() })}
      {field('pet_weight_kg', 'Weight (kg)', { type: 'number', min: 0, max: 120, step: 'any' })}
      {field('pet_temperament', 'Temperament', {
        required: true,
        choices: [['calm', 'Calm'], ['anxious', 'Anxious'], ['reactive', 'Reactive']],
      })}
      {field('pet_allergies', 'Allergies')}
      {field('clinic_service_id', 'Wants', {
        required: true,
        disabled: false,
        choices: services.map((service) => [service.id, service.name]),
      })}
      {field('enquiry_source', 'Source', { required: true, disabled: false, choices: Object.entries(SOURCES) })}
    </>
  )
}

export default EnquiryFields
