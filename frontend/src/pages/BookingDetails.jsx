import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import BillButton from '../components/BillButton.jsx'
import EnquiryFields from '../components/EnquiryFields.jsx'
import KennelPicker from '../components/KennelPicker.jsx'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import SlotPicker from '../components/SlotPicker.jsx'
import { STATUSES, toForm, toValues } from '../enquiry.js'
import { capital, longDay, today } from '../format.js'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import { call } from '../odoo.js'
import './Boarding.css'
import './BookingDetails.css'
import './Enquiries.css'

// What was booked, with links to carry on
function Booked({ enquiry }) {
  const { booking } = enquiry
  const source = { appointment: { appointment_ids: [booking.id] }, stay: { boarding_ids: [booking.id] } }[booking.kind]
  return (
    <section className="card booking-details-card">
      <h2>Booked</h2>
      <div className="notice ok" role="status">
        <strong>
          {enquiry.service} for {enquiry.pet_name}
        </strong>
        <br />
        {[longDay(booking.day), booking.time, booking.with].filter(Boolean).join(', ')}. Status:{' '}
        {capital(booking.state).toLowerCase()}.
      </div>
      <div className="booking-detail-actions">
        {booking.kind === 'appointment' && (
          <Link className="btn" to={`/appointments?day=${booking.day}&open=${booking.id}`}>
            Open in the schedule
          </Link>
        )}
        {booking.kind === 'appointment' && enquiry.service_type === 'consultation' && (
          <Link className="btn-secondary" to={`/visit/${booking.id}`}>
            Vet visit
          </Link>
        )}
        {booking.kind === 'stay' && (
          <Link className="btn" to={`/boarding?day=${booking.day}&open=${booking.id}`}>
            Open on the board
          </Link>
        )}
        <BillButton billId={booking.bill_id} {...source} />
        <Link className="btn-secondary" to={`/pets/${enquiry.pet_id}`}>
          Pet record
        </Link>
      </div>
    </section>
  )
}

// Choose when, then turn the enquiry into an owner, a pet and a booking
function BookIt({ enquiry, form, service, onBooked }) {
  const [slot, setSlot] = useState(null)
  const [stay, setStay] = useState({ check_in: today(), nights: 1, kennel_id: null })
  const [diet, setDiet] = useState('')
  const [medication, setMedication] = useState('')
  const booking = useAction()

  if (!service || !form.pet_species) {
    return <p className="muted">Choose dog or cat and what the owner wants to see the free times.</p>
  }

  const isVisit = ['consultation', 'grooming'].includes(service.type)
  const isStay = service.type === 'boarding'

  const book = () =>
    booking.run(async () => {
      if (!document.getElementById('enquiry-form').reportValidity()) return
      const details = isVisit
        ? { start: slot.start, staff_id: slot.staff_id, room_id: slot.room_id }
        : isStay
          ? { ...stay, diet: diet.trim() || false, medication: medication.trim() || false }
          : {}
      await call('crm.lead', 'save_enquiry', [toValues(form), enquiry.id])
      onBooked(await call('crm.lead', 'book', [[enquiry.id]], details))
    })

  return (
    <>
      {isVisit && (
        <SlotPicker
          loadKey={`${service.id} ${enquiry.pet_id} ${form.pet_temperament}`}
          load={(day) =>
            call('pashu.appointment', 'free_slots', [
              service.id,
              day,
              enquiry.pet_id || false,
              form.pet_temperament || false,
            ])
          }
          picked={slot}
          onPick={setSlot}
        />
      )}
      {isStay && (
        <div className="booking-picker">
          <KennelPicker species={form.pet_species} value={stay} onChange={setStay} />
          <div className="booking-fields-grid">
            <label className="field">
              Food
              <input type="text" value={diet} onChange={(event) => setDiet(event.target.value)} />
            </label>
            <label className="field">
              Medicine to give
              <input type="text" value={medication} onChange={(event) => setMedication(event.target.value)} />
            </label>
          </div>
        </div>
      )}
      {!isVisit && !isStay && <p>{service.name} has no date. Converting it makes the bill.</p>}
      {slot && <div className="notice ok">{slot.label}</div>}
      <Messages error={booking.error} />
      <div className="booking-detail-actions">
        <button
          type="button"
          className="btn"
          disabled={booking.isBusy || (isVisit && !slot) || (isStay && !stay.kennel_id)}
          onClick={book}
        >
          Convert to Booking
        </button>
      </div>
    </>
  )
}

function Details({ enquiry, options, onChange }) {
  const [form, setForm] = useState(() => toForm(enquiry))
  const [notice, setNotice] = useState('')
  const saving = useAction()
  const service = options.find((product) => product.id === Number(form.clinic_service_id))

  function saveDetails(event) {
    event.preventDefault()
    setNotice('')
    saving.run(async () => {
      const saved = await call('crm.lead', 'save_enquiry', [toValues(form), enquiry.id])
      setForm(toForm(saved))
      onChange(saved)
      setNotice('Enquiry details saved.')
    })
  }

  const change = (method) => () =>
    saving.run(async () => {
      await call('crm.lead', method, [[enquiry.id]])
      setNotice('')
      onChange(await call('crm.lead', 'get_enquiry', [[enquiry.id]]))
    })

  return (
    <>
      <section className="card booking-details-card">
        <div className="booking-details-heading">
          <h2>{enquiry.contact_name}</h2>
          <span className={`enquiry-status status-${STATUSES[enquiry.status].toLowerCase()}`}>
            {STATUSES[enquiry.status]}
          </span>
        </div>
        <form id="enquiry-form" className="booking-details-form" onSubmit={saveDetails}>
          {enquiry.pet_id && (
            <p className="muted">
              The owner and pet are saved. Change them on the <Link to={`/pets/${enquiry.pet_id}`}>pet record</Link>.
            </p>
          )}
          <div className="booking-fields-grid">
            <EnquiryFields form={form} onChange={setForm} options={options} isLocked={Boolean(enquiry.pet_id)} />
          </div>
          <label className="field">
            Notes
            <textarea rows="3" value={form.notes} onChange={(event) => setForm({ ...form, notes: event.target.value })} />
          </label>
          {notice && (
            <div className="notice ok" role="status">
              {notice}
            </div>
          )}
          <Messages error={saving.error} />
          <div className="booking-detail-actions">
            <button type="submit" className="btn-secondary" disabled={saving.isBusy}>
              Save Changes
            </button>
            {enquiry.status === 'new' && (
              <button
                type="button"
                className="btn-secondary"
                disabled={saving.isBusy}
                onClick={change('action_set_lost')}
              >
                Mark as Lost
              </button>
            )}
            {enquiry.status === 'lost' && (
              <button
                type="button"
                className="btn-secondary"
                disabled={saving.isBusy}
                onClick={change('action_unarchive')}
              >
                Reopen
              </button>
            )}
          </div>
        </form>
      </section>

      {enquiry.status === 'booked' && <Booked enquiry={enquiry} />}
      {enquiry.status === 'new' && (
        <section className="card booking-details-card">
          <h2>Book it</h2>
          <BookIt
            key={`${form.clinic_service_id} ${form.pet_species} ${form.pet_temperament}`}
            enquiry={enquiry}
            form={form}
            service={service}
            onBooked={onChange}
          />
        </section>
      )}
    </>
  )
}

function BookingDetails() {
  const id = Number(useParams().enquiryId)
  const { data, error, setData } = useLoad(
    () => Promise.all([call('crm.lead', 'get_enquiry', [[id]]), call('pashu.app', 'options')]),
    id,
  )

  return (
    <Page
      title="Booking details"
      subtitle="Check the details, choose a time, and convert the enquiry"
      actions={
        <Link className="btn-secondary booking-back-link" to="/">
          Back to enquiries
        </Link>
      }
    >
      <Messages error={error} isReady={Boolean(data)} />
      {data && (
        <Details key={id} enquiry={data[0]} options={data[1]} onChange={(enquiry) => setData([enquiry, data[1]])} />
      )}
    </Page>
  )
}

export default BookingDetails
