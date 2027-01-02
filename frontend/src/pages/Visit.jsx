import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import BillButton from '../components/BillButton.jsx'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import useSession from '../context/useSession.js'
import { capital, longDay, shortDay, weekDay } from '../format.js'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import { call } from '../odoo.js'
import './Visit.css'

function PatientCard({ card, reason }) {
  const weights = card.visits.filter((visit) => visit.weight_kg).slice(0, 4).reverse()
  const heaviest = Math.max(...weights.map((visit) => visit.weight_kg), 1)
  return (
    <section className="card visit-card" aria-label="Patient summary">
      <div className="visit-pet-header">
        <h2>{card.name}</h2>
        <p className="muted">
          {[card.breed || capital(card.species), card.age, card.weight_kg && `${card.weight_kg} kg`, card.owner.name]
            .filter(Boolean)
            .join(', ')}
        </p>
      </div>

      <div className={`visit-allergy-box${card.allergies ? ' notice bad' : ''}`}>
        <strong>Allergies:</strong> {card.allergies || 'None known'}. {capital(card.temperament)} temperament.
      </div>
      {reason && (
        <p className="visit-history-text">
          <strong>Came for:</strong> {reason}
        </p>
      )}

      {weights.length > 0 && (
        <div className="visit-section">
          <h3 className="visit-section-title">Weight</h3>
          <div className="visit-weight-chart" role="img" aria-label={`Weight history for ${card.name}`}>
            {weights.map((visit) => (
              <div className="visit-weight-bar-group" key={visit.id}>
                <span className="visit-weight-value">{visit.weight_kg}</span>
                <div
                  className="visit-weight-bar"
                  style={{ height: Math.max(24, Math.round((visit.weight_kg / heaviest) * 70)) }}
                />
                <span className="visit-weight-label">{shortDay(visit.day)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="visit-section">
        <h3 className="visit-section-title">Past visits and prescriptions</h3>
        {card.visits.length === 0 && <p className="visit-history-text">No visits yet.</p>}
        {card.visits.map((visit) => (
          <p className="visit-history-text" key={visit.id}>
            <strong>{shortDay(visit.day)}:</strong> {visit.diagnosis || 'No diagnosis'}
            {visit.medicines.map((medicine) => `. ${medicine.name}, ${medicine.dosage}`).join('')}
          </p>
        ))}
      </div>

      <div className="visit-section">
        <h3 className="visit-section-title">Vaccines</h3>
        {card.vaccines.length === 0 && <p className="visit-history-text">None given here yet.</p>}
        {card.vaccines.map((vaccine) => (
          <p className="visit-history-text" key={vaccine.id}>
            <strong>{vaccine.vaccine}</strong>, {vaccine.dose.toLowerCase()}, {shortDay(vaccine.given_on)}
            {vaccine.status === 'overdue' && <span className="chip bad">Next one is overdue</span>}
          </p>
        ))}
      </div>
    </section>
  )
}

// Keeps the vet's notes until they are saved
function Notes({ screen, onSaved }) {
  const { can } = useSession()
  const { appointment, visit, medicines, vaccines } = screen
  const [isEditing, setEditing] = useState(!visit && screen.can_write)
  const [notes, setNotes] = useState({
    symptoms: visit?.symptoms || '',
    diagnosis: visit?.diagnosis || '',
    notes: visit?.notes || '',
    weight_kg: visit?.weight_kg || '',
    medicines: visit?.medicines || [],
    vaccine_ids: visit?.vaccine_ids || [],
  })
  const saving = useAction()

  const update = (change) => setNotes((current) => ({ ...current, ...change }))
  const text = (name) => ({
    value: notes[name],
    disabled: !isEditing,
    onChange: (event) => update({ [name]: event.target.value }),
  })
  const changeMedicine = (productId, change) =>
    update({
      medicines: notes.medicines.map((line) => (line.product_id === productId ? { ...line, ...change } : line)),
    })

  function save(event) {
    event.preventDefault()
    saving.run(async () => {
      const values = {
        ...notes,
        weight_kg: Number(notes.weight_kg),
        medicines: notes.medicines.map((line) => ({ ...line, quantity: Number(line.quantity) })),
      }
      const saved = await call('pashu.visit', 'save_visit', [appointment.id, values])
      setEditing(false)
      onSaved(saved)
    })
  }

  return (
    <section className="card visit-card visit-card--notes" aria-label="Today's notes">
      <h2 className="visit-notes-title">
        {appointment.time}, {appointment.vet}
      </h2>

      <form className="visit-form" onSubmit={save}>
        <div className="visit-row-two">
          <label className="field visit-field">
            <span>
              Symptoms <span className="visit-required-star">*</span>
            </span>
            <input type="text" required maxLength={200} placeholder="None, for a check-up" {...text('symptoms')} />
          </label>
          <label className="field visit-field">
            <span>
              Weight (kg) <span className="visit-required-star">*</span>
            </span>
            <input type="number" required min="0.1" max="120" step="any" {...text('weight_kg')} />
          </label>
        </div>

        <label className="field visit-field">
          <span>
            Diagnosis <span className="visit-required-star">*</span>
          </span>
          <textarea required maxLength={500} {...text('diagnosis')} />
        </label>

        <div className="visit-section">
          <h3 className="visit-section-title">Medicines</h3>
          {notes.medicines.length > 0 && (
            <div className="table-scroll">
              <table className="visit-meds-table">
                <thead>
                  <tr>
                    <th scope="col">Medicine</th>
                    <th scope="col">Dose</th>
                    <th scope="col">Qty</th>
                    <th scope="col">In stock</th>
                  </tr>
                </thead>
                <tbody>
                  {notes.medicines.map((line) => {
                    const medicine = medicines.find((item) => item.id === line.product_id)
                    return (
                      <tr key={line.product_id}>
                        <th scope="row" className="visit-med-name">
                          {medicine?.name}
                          {isEditing && (
                            <button
                              type="button"
                              className="visit-med-remove"
                              onClick={() =>
                                update({ medicines: notes.medicines.filter((item) => item !== line) })
                              }
                            >
                              Remove
                            </button>
                          )}
                        </th>
                        <td className="visit-field">
                          <input
                            type="text"
                            required
                            aria-label={`Dose of ${medicine?.name}`}
                            placeholder="1 tablet twice a day"
                            value={line.dosage || ''}
                            disabled={!isEditing}
                            onChange={(event) => changeMedicine(line.product_id, { dosage: event.target.value })}
                          />
                        </td>
                        <td className="visit-field visit-med-qty">
                          <input
                            type="number"
                            required
                            min="1"
                            max={isEditing ? medicine?.left : undefined}
                            step="1"
                            aria-label={`Quantity of ${medicine?.name}`}
                            value={line.quantity}
                            disabled={!isEditing}
                            onChange={(event) => changeMedicine(line.product_id, { quantity: event.target.value })}
                          />
                        </td>
                        <td className="visit-med-stock">{medicine?.left}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
          {isEditing && (
            <label className="field visit-field visit-add">
              Add a medicine
              <select
                value=""
                onChange={(event) =>
                  update({
                    medicines: [
                      ...notes.medicines,
                      { product_id: Number(event.target.value), dosage: '', quantity: 1 },
                    ],
                  })
                }
              >
                <option value="">Choose</option>
                {medicines
                  .filter((medicine) => !notes.medicines.some((line) => line.product_id === medicine.id))
                  .map((medicine) => (
                    <option key={medicine.id} value={medicine.id} disabled={medicine.left < 1}>
                      {medicine.name}, {medicine.left} left
                    </option>
                  ))}
              </select>
            </label>
          )}
          {!isEditing && !notes.medicines.length && <p className="visit-history-text">None.</p>}
        </div>

        <div className="visit-section">
          <h3 className="visit-section-title">Vaccine given today</h3>
          {vaccines.map((vaccine) => {
            const isGiven = notes.vaccine_ids.includes(vaccine.id)
            if (!isEditing && !isGiven) return null
            return (
              <label className="visit-vaccine" key={vaccine.id}>
                <input
                  type="checkbox"
                  checked={isGiven}
                  disabled={!isEditing || (!isGiven && vaccine.left < 1)}
                  onChange={() =>
                    update({
                      vaccine_ids: isGiven
                        ? notes.vaccine_ids.filter((id) => id !== vaccine.id)
                        : [...notes.vaccine_ids, vaccine.id],
                    })
                  }
                />
                <span>
                  <strong>{vaccine.name}</strong>, {vaccine.dose.toLowerCase()}, {vaccine.left} left
                  {isGiven && <span className="chip ok">Next due {longDay(vaccine.next_due_on)}</span>}
                </span>
              </label>
            )
          })}
          {!isEditing && !notes.vaccine_ids.length && <p className="visit-history-text">None.</p>}
        </div>

        <label className="field visit-field">
          Notes for the next visit
          <input type="text" {...text('notes')} />
        </label>

        <Messages error={saving.error} />
        <div className="visit-footer">
          {isEditing && (
            <button type="submit" className="btn visit-submit-btn" disabled={saving.isBusy}>
              {visit ? 'Save changes' : 'Complete visit'}
            </button>
          )}
          {!isEditing && visit && (
            <div className="notice ok visit-status-notice" role="status">
              <strong>Visit completed.</strong>{' '}
              {screen.is_billed ? 'It is on a confirmed bill.' : 'The front desk can make the bill.'}
            </div>
          )}
          {!isEditing && visit && screen.can_write && !screen.is_billed && (
            <button type="button" className="btn-secondary visit-submit-btn" onClick={() => setEditing(true)}>
              Change the notes
            </button>
          )}
          {!visit && !screen.can_write && (
            <p className="visit-history-text">The vet fills this in. You can read it here afterwards.</p>
          )}
          {visit && can('front_desk') && (
            <BillButton
              billId={appointment.bill_id}
              appointment_ids={[appointment.id]}
              className="btn visit-submit-btn"
            />
          )}
          <Link className="btn-secondary visit-submit-btn" to={`/health-card/${screen.card.id}`}>
            Health card
          </Link>
        </div>
      </form>
    </section>
  )
}

// Design: docs/design/3-vet-visit.png
function Visit() {
  const navigate = useNavigate()
  const askedId = Number(useParams().appointmentId) || null
  const [pickedDay, setPickedDay] = useState(null)

  // An appointment opened from another screen decides the day
  const asked = useLoad(
    () => (askedId ? call('pashu.visit', 'open_visit', [askedId]) : null),
    askedId,
    { keep: true },
  )
  const askedDay = askedId && asked.data?.appointment.id === askedId ? asked.data.appointment.day : null
  const day = pickedDay || askedDay
  const isWaiting = askedId && !day && !asked.error
  const list = useLoad(() => (isWaiting ? null : call('pashu.appointment', 'vet_day', [day || false])), `${isWaiting} ${day}`, {
    keep: true,
  })

  const appointments = list.data?.appointments || []
  const firstId = (appointments.find((item) => item.state !== 'completed') || appointments[0])?.id
  const activeId = askedId || firstId || null
  const other = useLoad(
    () => (activeId && activeId !== askedId ? call('pashu.visit', 'open_visit', [activeId]) : null),
    `${activeId} ${askedId}`,
  )
  const { data: screen, error, setData } = askedId ? asked : other
  const shownDay = list.data?.day

  return (
    <Page
      title="Vet visit"
      subtitle={shownDay ? longDay(shownDay) : ''}
      actions={
        <>
          <input
            type="date"
            className="visit-day"
            aria-label="Day"
            value={shownDay || ''}
            onChange={(event) => {
              if (!event.target.value) return
              setPickedDay(event.target.value)
              navigate('/visit')
            }}
          />
          {appointments.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`visit-slot-btn${item.id === activeId ? ' active' : ''}`}
              aria-pressed={item.id === activeId}
              title={item.staff}
              onClick={() => {
                setPickedDay(shownDay)
                navigate(`/visit/${item.id}`)
              }}
            >
              {item.is_emergency && <span className="chip bad">Emergency</span>} {item.time} {item.pet}
              {item.state === 'completed' && ' ✓'}
            </button>
          ))}
        </>
      }
    >
      <Messages error={list.error || error} isReady={Boolean(list.data)} />
      {list.data && !activeId && (
        <section className="card">
          <p>No consultations on {weekDay(shownDay)}. Choose another day, or book one in the schedule.</p>
        </section>
      )}
      {screen && screen.appointment.id === activeId && (
        <div className="visit-columns">
          <PatientCard card={screen.card} reason={screen.appointment.reason} />
          <Notes
            key={activeId}
            screen={screen}
            onSaved={(saved) => {
              setData(saved)
              list.reload()
            }}
          />
        </div>
      )}
    </Page>
  )
}

export default Visit
