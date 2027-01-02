import { useState } from 'react'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import { call } from '../odoo.js'
import Messages from './Messages.jsx'
import PetSelect from './PetSelect.jsx'
import './EmergencyPanel.css'

const EMPTY = { contact_name: '', phone: '', pet_name: '', pet_species: '' }

// An emergency walks in: choose the pet, then the quickest vet. onDone gets the booking.
function EmergencyPanel({ onDone, onClose }) {
  const [isNew, setNew] = useState(false)
  const [petId, setPetId] = useState(null)
  const [form, setForm] = useState(EMPTY)
  const [reason, setReason] = useState('')
  const [chosen, setChosen] = useState(0)
  const knownPet = isNew ? null : petId
  const options = useLoad(
    () => call('pashu.appointment', 'emergency_options', [knownPet || false]),
    String(knownPet),
    { keep: true },
  )
  const saving = useAction()
  const option = options.data?.[chosen]

  function field(name, label, input = {}) {
    return (
      <label className="field">
        {label}
        <input
          type="text"
          required
          maxLength="80"
          value={form[name]}
          onChange={(event) => setForm({ ...form, [name]: event.target.value })}
          {...input}
        />
      </label>
    )
  }

  function save(event) {
    event.preventDefault()
    saving.run(async () => {
      try {
        const who = isNew ? { new_pet: form } : { pet_id: petId }
        onDone(await call('pashu.appointment', 'book_emergency', [option], { ...who, reason }))
      } catch (problem) {
        setChosen(0)
        options.reload() // the schedule may have changed
        throw problem
      }
    })
  }

  return (
    <form className="emergency" onSubmit={save}>
      <h2>Emergency walk-in</h2>
      {isNew ? (
        <>
          {field('contact_name', "Owner's name")}
          {field('phone', 'Phone number', { type: 'tel', inputMode: 'numeric', minLength: 10, maxLength: 16 })}
          {field('pet_name', "Pet's name")}
          <label className="field">
            Dog or cat
            <select
              required
              value={form.pet_species}
              onChange={(event) => setForm({ ...form, pet_species: event.target.value })}
            >
              <option value="">Choose</option>
              <option value="dog">Dog</option>
              <option value="cat">Cat</option>
            </select>
          </label>
        </>
      ) : (
        <PetSelect
          value={petId}
          onChange={(pet) => {
            setPetId(pet?.id || null)
            setChosen(0)
          }}
        />
      )}
      <button
        type="button"
        className="emergency-switch"
        onClick={() => {
          setNew(!isNew)
          setChosen(0)
        }}
      >
        {isNew ? 'Choose a pet we know' : 'This pet is new here'}
      </button>
      <label className="field">
        What happened?
        <input type="text" maxLength="200" value={reason} onChange={(event) => setReason(event.target.value)} />
      </label>

      <fieldset className="emergency-options">
        <legend>Who can see them</legend>
        {options.data?.map((row, index) => (
          <label key={`${row.start} ${row.staff_id} ${row.move?.id}`} className="emergency-option">
            <input type="radio" name="option" checked={index === chosen} onChange={() => setChosen(index)} />
            <span>
              <strong>{row.is_now ? 'Now' : row.time}</strong> with {row.staff}, {row.room}
              {row.move && (
                <small>
                  {row.move.pet} moves from {row.move.from} to {row.move.time}
                  {row.move.staff !== row.staff && ` with ${row.move.staff}`}
                </small>
              )}
            </span>
          </label>
        ))}
        {options.data?.length === 0 && <p className="appt-note">No vet is free before closing time today.</p>}
      </fieldset>
      <Messages error={options.error || saving.error} isReady={Boolean(options.data)} />
      <button
        type="submit"
        className="btn emergency-btn"
        disabled={saving.isBusy || options.isLoading || !option || (!isNew && !petId)}
      >
        {isNew || petId ? 'Check in now' : 'Choose a pet first'}
      </button>
      <button type="button" className="btn-secondary" onClick={onClose}>
        Close
      </button>
    </form>
  )
}

export default EmergencyPanel
