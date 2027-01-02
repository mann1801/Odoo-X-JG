import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import Page from '../components/Page.jsx'
import useEnquiries from '../context/useEnquiries.js'
import './BookingDetails.css'

const wantsOptions = ['Vet consultation', 'Boarding', 'Full grooming']
const sourceOptions = ['Call', 'Walk-in', 'WhatsApp']

function BookingDetails() {
  const { enquiryId } = useParams()
  const id = Number(enquiryId)
  const { enquiries, setEnquiries } = useEnquiries()
  const enquiry = enquiries.find((item) => item.id === id)
  const [editing, setEditing] = useState({ id: null, values: null })
  const [notice, setNotice] = useState('')
  const [errors, setErrors] = useState({})
  const form = !enquiry
    ? null
    : editing.id === id
      ? editing.values
      : {
          ...enquiry,
          phone: enquiry.phone.replace(/\D/g, ''),
          bookingDate: enquiry.bookingDate || '',
          startTime: enquiry.startTime || '',
          endTime: enquiry.endTime || '',
        }

  function updateForm(event) {
    const { name, value } = event.target
    const filteredValue =
      name === 'owner' || name === 'pet'
        ? value.replace(/[^A-Za-z ]/g, '').replace(/ {2,}/g, ' ')
        : name === 'phone'
          ? value.replace(/\D/g, '').slice(0, 10)
          : value
    setEditing((current) => ({
      id,
      values: { ...(current.id === id ? current.values : form), [name]: filteredValue },
    }))
    setErrors((current) => {
      const next = { ...current }
      delete next[name]
      if (name === 'startTime' || name === 'endTime') {
        delete next.endTime
      }
      return next
    })
    setNotice('')
  }

  function validateForm() {
    const nextErrors = {}
    const owner = form.owner.trim()
    const pet = form.pet.trim()

    if (!owner) {
      nextErrors.owner = 'Owner name is required.'
    }

    if (!/^\d{10}$/.test(form.phone)) {
      nextErrors.phone = 'Enter a 10-digit phone number.'
    }

    if (!pet) {
      nextErrors.pet = 'Pet name is required.'
    }

    if (!form.wants) {
      nextErrors.wants = 'Select what the customer wants.'
    }
    if (!form.source) {
      nextErrors.source = 'Select an enquiry source.'
    }
    if (!form.bookingDate) {
      nextErrors.bookingDate = 'Select a booking date.'
    }
    if (!form.startTime) {
      nextErrors.startTime = 'Select a start time.'
    }
    if (!form.endTime) {
      nextErrors.endTime = 'Select an end time.'
    }
    if (form.startTime && form.endTime && form.startTime > form.endTime) {
      nextErrors.endTime = 'End time must be on or after the start time.'
    }

    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  function persistDetails(status) {
    const updatedEnquiry = {
      ...form,
      owner: form.owner.trim(),
      phone: form.phone,
      pet: form.pet.trim(),
      status,
    }
    setEditing({ id, values: updatedEnquiry })
    setEnquiries((current) =>
      current.map((item) => (item.id === id ? updatedEnquiry : item)),
    )
  }

  function saveDetails(event) {
    event.preventDefault()
    if (!validateForm()) {
      setNotice('')
      return
    }
    persistDetails(enquiry.status)
    setNotice('Enquiry details saved.')
  }

  function updateStatus(status) {
    setEnquiries((current) =>
      current.map((item) => (item.id === id ? { ...item, status } : item)),
    )
    setNotice(status === 'Converted' ? 'Converted to booking.' : 'Enquiry marked as lost.')
  }

  function convertToBooking() {
    if (!validateForm()) {
      setNotice('')
      return
    }
    persistDetails('Converted')
    setNotice('Converted to booking.')
  }

  function field(name, label, options, type = 'text') {
    const required = [
      'owner',
      'phone',
      'pet',
      'wants',
      'source',
      'bookingDate',
      'startTime',
      'endTime',
    ].includes(name)
    return (
      <label className="field" key={name}>
        <span>
          {label}
          {required && (
            <span className="booking-required-mark" aria-label="required">
              {' '}*
            </span>
          )}
        </span>
        {options ? (
          <select
            name={name}
            value={form[name] || ''}
            onChange={updateForm}
            required={required}
            aria-invalid={Boolean(errors[name])}
            aria-describedby={errors[name] ? `${name}-error` : undefined}
          >
            <option value="">Select {label.toLowerCase()}</option>
            {options.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        ) : (
          <input
            name={name}
            type={type}
            value={form[name] || ''}
            onChange={updateForm}
            required={required}
            pattern={
              name === 'phone'
                ? '[0-9]{10}'
                : undefined
            }
            inputMode={name === 'phone' ? 'numeric' : undefined}
            aria-invalid={Boolean(errors[name])}
            aria-describedby={errors[name] ? `${name}-error` : undefined}
          />
        )}
        {errors[name] && (
          <span className="booking-field-error" id={`${name}-error`}>
            {errors[name]}
          </span>
        )}
      </label>
    )
  }

  if (!enquiry || !form) {
    return (
      <Page title="Booking Details" subtitle="Enquiry not found">
        <section className="card booking-details-card">
          <p>This enquiry is no longer available.</p>
          <Link className="btn-secondary booking-back-link" to="/">
            Back to Enquiries
          </Link>
        </section>
      </Page>
    )
  }

  return (
    <Page
      title="Booking Details"
      subtitle={`Enquiry for ${enquiry.owner}`}
      actions={
        <Link className="btn-secondary booking-back-link" to="/">
          Back to Enquiries
        </Link>
      }
    >
      <section className="card booking-details-card">
        <div className="booking-details-heading">
          <h2>{form.pet || 'Pet details'}</h2>
          <span className={`enquiry-status status-${enquiry.status.toLowerCase()}`}>
            {enquiry.status}
          </span>
        </div>
        <form className="booking-details-form" onSubmit={saveDetails} noValidate>
          {Object.keys(errors).length > 0 && (
            <div className="notice bad booking-validation-summary" role="alert">
              <strong>Fix these issues before continuing:</strong>
              <ul>
                {Object.entries(errors).map(([name, message]) => (
                  <li key={name}>{message}</li>
                ))}
              </ul>
            </div>
          )}
          <div className="booking-fields-grid">
            {field('owner', 'Owner name')}
            {field('phone', 'Phone number')}
            {field('pet', 'Pet name')}
            {field('breed', 'Breed')}
            {field('age', 'Age')}
            {field('weight', 'Weight')}
            {field('temperament', 'Temperament')}
            {field('allergies', 'Allergies')}
            {field('wants', 'Wants', wantsOptions)}
            {field('source', 'Source', sourceOptions)}
            {field('bookingDate', 'Booking Date', null, 'date')}
            {field('startTime', 'Start Time', null, 'time')}
            {field('endTime', 'End Time', null, 'time')}
          </div>
          <label className="field">
            Notes
            <textarea name="notes" rows="4" value={form.notes || ''} onChange={updateForm} />
          </label>
          {notice && (
            <div className="notice ok" role="status">
              {notice}
            </div>
          )}
          <div className="booking-detail-actions">
            <button type="submit" className="btn">
              Save Changes
            </button>
            <button
              type="button"
              className="btn"
              onClick={convertToBooking}
              disabled={enquiry.status === 'Converted'}
            >
              Convert to Booking
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => updateStatus('Lost')}
              disabled={enquiry.status === 'Lost'}
            >
              Mark as Lost
            </button>
          </div>
        </form>
      </section>
    </Page>
  )
}

export default BookingDetails
