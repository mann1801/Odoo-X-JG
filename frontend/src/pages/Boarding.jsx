import { useState } from 'react'
import Page from '../components/Page.jsx'
import './Boarding.css'

const DAYS = [
  { key: 'sat2', short: 'Sat 2', label: 'Sat 2 Jan' },
  { key: 'sun3', short: 'Sun 3', label: 'Sun 3 Jan' },
  { key: 'mon4', short: 'Mon 4', label: 'Mon 4 Jan' },
  { key: 'tue5', short: 'Tue 5', label: 'Tue 5 Jan' },
  { key: 'wed6', short: 'Wed 6', label: 'Wed 6 Jan' },
  { key: 'thu7', short: 'Thu 7', label: 'Thu 7 Jan' },
  { key: 'fri8', short: 'Fri 8', label: 'Fri 8 Jan' },
  { key: 'sat9', short: 'Sat 9', label: 'Sat 9 Jan' },
]

const PET_OPTIONS = [
  { id: 'jimmy', label: 'Jimmy (dog), Kiran Bhatt', petName: 'Jimmy', species: 'dog' },
  { id: 'chiku', label: 'Chiku (dog), Yash Solanki', petName: 'Chiku', species: 'dog' },
  { id: 'bruno', label: 'Bruno (dog), Amit Desai', petName: 'Bruno', species: 'dog' },
  { id: 'luna', label: 'Luna (cat), Priya Shah', petName: 'Luna', species: 'cat' },
]

const KENNELS = [
  { id: 'D1', species: 'dog' },
  { id: 'D2', species: 'dog' },
  { id: 'D3', species: 'dog' },
  { id: 'D4', species: 'dog' },
  { id: 'D5', species: 'dog' },
  { id: 'D6', species: 'dog' },
  { id: 'D7', species: 'dog' },
  { id: 'D8', species: 'dog' },
  { id: 'C1', species: 'cat' },
  { id: 'C2', species: 'cat' },
  { id: 'C3', species: 'cat' },
  { id: 'C4', species: 'cat' },
]

const INITIAL_STAYS = [
  { kennel: 'D1', start: 0, nights: 3, pet: 'Snoopy', type: 'dog' },
  { kennel: 'D1', start: 6, nights: 2, pet: 'Goldie', type: 'dog' },
  { kennel: 'D2', start: 6, nights: 2, pet: 'Sunny', type: 'dog' },
  { kennel: 'D3', start: 6, nights: 2, pet: 'Rocky', type: 'dog' },
  { kennel: 'D4', start: 6, nights: 2, pet: 'Tiger', type: 'dog' },
  { kennel: 'D5', start: 6, nights: 2, pet: 'Coco', type: 'dog' },
  { kennel: 'D6', start: 6, nights: 2, pet: 'Max', type: 'dog' },
  { kennel: 'D7', start: 6, nights: 2, pet: 'Simba', type: 'dog' },
  { kennel: 'D8', start: 6, nights: 2, pet: 'Oreo', type: 'dog' },
  { kennel: 'C1', start: 6, nights: 2, pet: 'Misty', type: 'cat' },
]

const INITIAL_CARE_TASKS = [
  { id: 'walk', text: 'Evening walk', time: '5:00 PM', done: false },
  { id: 'photo', text: 'Send photo update', time: '6:00 PM', done: false },
  { id: 'meal', text: 'Evening meal', time: '7:00 PM', done: false },
  { id: 'meds', text: 'Antibiotic, 1 tablet (tomorrow)', time: '8:00 AM', done: false },
]

function buildOccupancy(stays) {
  const map = {}
  for (const kennel of KENNELS) {
    map[kennel.id] = Array(DAYS.length).fill(null)
  }
  for (const stay of stays) {
    const row = map[stay.kennel]
    if (!row) continue
    for (let i = 0; i < stay.nights; i += 1) {
      const dayIndex = stay.start + i
      if (dayIndex >= 0 && dayIndex < DAYS.length) {
        row[dayIndex] = { pet: stay.pet, type: stay.type }
      }
    }
  }
  return map
}

function findFreeKennel(occupancy, species, startIndex, nights) {
  const candidates = KENNELS.filter((k) => k.species === species)
  for (const kennel of candidates) {
    const row = occupancy[kennel.id]
    let free = true
    for (let i = 0; i < nights; i += 1) {
      if (row[startIndex + i] !== null) {
        free = false
        break
      }
    }
    if (free) return kennel.id
  }
  return null
}

function validateStay(form, occupancy) {
  const fieldErrors = {}
  const selectedPet = PET_OPTIONS.find((p) => p.id === form.petId)
  const startIndex = Number(form.checkIn)
  const nights = Number(form.nights)

  if (!form.petId || !selectedPet) {
    fieldErrors.petId = 'Please select a pet.'
  }
  if (form.checkIn === '' || Number.isNaN(startIndex) || startIndex < 0 || startIndex >= DAYS.length) {
    fieldErrors.checkIn = 'Please choose a valid check-in date.'
  }
  if (form.nights === '' || Number.isNaN(nights) || nights < 1) {
    fieldErrors.nights = 'Choose at least 1 night.'
  } else if (!fieldErrors.checkIn && startIndex + nights > DAYS.length) {
    fieldErrors.nights = `Max ${DAYS.length - startIndex} night${DAYS.length - startIndex === 1 ? '' : 's'} from ${DAYS[startIndex].short}.`
  }

  if (Object.keys(fieldErrors).length > 0) {
    return { valid: false, fieldErrors, availableKennel: null, fullSpecies: null }
  }

  const availableKennel = findFreeKennel(occupancy, selectedPet.species, startIndex, nights)
  if (!availableKennel) {
    return {
      valid: false,
      fieldErrors,
      availableKennel: null,
      fullSpecies: selectedPet.species,
    }
  }

  return {
    valid: true,
    fieldErrors,
    availableKennel,
    fullSpecies: null,
  }
}

// Design: docs/design/4-boarding.png (frontend-only state and validation)
function Boarding() {
  const [stays, setStays] = useState(INITIAL_STAYS)
  const [form, setForm] = useState({
    petId: 'jimmy',
    checkIn: '6',
    nights: '2',
  })
  const [successMessage, setSuccessMessage] = useState('')
  const [careTasks, setCareTasks] = useState(INITIAL_CARE_TASKS)

  const occupancy = buildOccupancy(stays)
  const validation = validateStay(form, occupancy)
  const selectedPet = PET_OPTIONS.find((p) => p.id === form.petId)
  const totalKennels = selectedPet?.species === 'cat' ? 4 : 8

  function handleFieldChange(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }))
    setSuccessMessage('')
  }

  function handleSubmit(event) {
    event.preventDefault()
    if (!validation.valid || !selectedPet || !validation.availableKennel) {
      setSuccessMessage('')
      return
    }

    const startIndex = Number(form.checkIn)
    const nights = Number(form.nights)
    setStays((prev) => [
      ...prev,
      {
        kennel: validation.availableKennel,
        start: startIndex,
        nights,
        pet: selectedPet.petName,
        type: 'new',
      },
    ])
    setSuccessMessage(
      `${selectedPet.petName} booked in ${validation.availableKennel} from ${DAYS[startIndex].label} for ${nights} night${nights === 1 ? '' : 's'}.`
    )
  }

  function toggleCareTask(taskId) {
    setCareTasks((prev) =>
      prev.map((task) => (task.id === taskId ? { ...task, done: !task.done } : task))
    )
  }

  return (
    <Page title="Boarding" subtitle="8 dog kennels and 4 cat kennels">
      <div className="board-layout">
        <section className="card board-schedule-card" aria-label="Kennel boarding schedule">
          <div className="board-legend" aria-label="Schedule legend">
            <span className="board-legend-item">
              <span className="board-swatch board-swatch--dog" aria-hidden="true" />
              Dog staying
            </span>
            <span className="board-legend-item">
              <span className="board-swatch board-swatch--cat" aria-hidden="true" />
              Cat staying
            </span>
            <span className="board-legend-item">
              <span className="board-swatch board-swatch--new" aria-hidden="true" />
              New booking
            </span>
          </div>

          <div className="board-grid-wrap">
            <div className="board-grid-head">
              <span>Kennel</span>
              {DAYS.map((day) => (
                <span key={day.key}>{day.short}</span>
              ))}
            </div>

            <div className="board-rows">
              {KENNELS.map((kennel) => (
                <div key={kennel.id} className="board-row">
                  <span className="board-kennel-label">{kennel.id}</span>
                  {DAYS.map((day, dayIndex) => {
                    const cell = occupancy[kennel.id][dayIndex]
                    const cellClass = cell ? `board-cell board-cell--${cell.type}` : 'board-cell'
                    return (
                      <div key={day.key} className={cellClass}>
                        {cell ? cell.pet : ''}
                      </div>
                    )
                  })}
                </div>
              ))}
            </div>
          </div>
        </section>

        <div className="board-side">
          <form className="card board-book-card" onSubmit={handleSubmit} noValidate>
            <h2>Book a stay</h2>

            <label className="field">
              Pet
              <select
                value={form.petId}
                onChange={(e) => handleFieldChange('petId', e.target.value)}
                className={validation.fieldErrors.petId ? 'board-input-invalid' : ''}
                aria-invalid={Boolean(validation.fieldErrors.petId)}
              >
                <option value="">Select a pet</option>
                {PET_OPTIONS.map((pet) => (
                  <option key={pet.id} value={pet.id}>
                    {pet.label}
                  </option>
                ))}
              </select>
              {validation.fieldErrors.petId && (
                <span className="board-field-error" role="alert">
                  {validation.fieldErrors.petId}
                </span>
              )}
            </label>

            <div className="board-field-row">
              <label className="field">
                Check in
                <select
                  value={form.checkIn}
                  onChange={(e) => handleFieldChange('checkIn', e.target.value)}
                  className={validation.fieldErrors.checkIn ? 'board-input-invalid' : ''}
                  aria-invalid={Boolean(validation.fieldErrors.checkIn)}
                >
                  <option value="">Select date</option>
                  {DAYS.map((day, index) => (
                    <option key={day.key} value={String(index)}>
                      {day.label}
                    </option>
                  ))}
                </select>
                {validation.fieldErrors.checkIn && (
                  <span className="board-field-error" role="alert">
                    {validation.fieldErrors.checkIn}
                  </span>
                )}
              </label>

              <label className="field">
                Nights
                <select
                  value={form.nights}
                  onChange={(e) => handleFieldChange('nights', e.target.value)}
                  className={validation.fieldErrors.nights ? 'board-input-invalid' : ''}
                  aria-invalid={Boolean(validation.fieldErrors.nights)}
                >
                  <option value="">Select</option>
                  {[1, 2, 3, 4, 5, 6, 7].map((count) => (
                    <option key={count} value={String(count)}>
                      {count}
                    </option>
                  ))}
                </select>
                {validation.fieldErrors.nights && (
                  <span className="board-field-error" role="alert">
                    {validation.fieldErrors.nights}
                  </span>
                )}
              </label>
            </div>

            {validation.fullSpecies && !successMessage && (
              <div className="notice bad board-notice" role="alert">
                <strong>No {validation.fullSpecies} kennel is free</strong>
                <span>
                  All {totalKennels} are booked for these dates. Try different dates.
                </span>
              </div>
            )}

            {validation.valid && !successMessage && (
              <div className="notice ok board-notice" role="status">
                <strong>Kennel {validation.availableKennel} is free</strong>
                <span>
                  {DAYS[Number(form.checkIn)].label} for {form.nights} night
                  {Number(form.nights) === 1 ? '' : 's'}.
                </span>
                <button type="submit" className="btn board-submit-btn">
                  Book stay
                </button>
              </div>
            )}

            {successMessage && (
              <div className="notice ok board-notice" role="status">
                <strong>Booking added.</strong>
                <span>{successMessage}</span>
              </div>
            )}
          </form>

          <section className="card board-care-card" aria-label="Snoopy's care today">
            <div className="board-care-head">
              <h2>Snoopy&apos;s care today</h2>
              <p className="muted">Kennel D1. Boiled rice, no dairy.</p>
            </div>

            <div className="board-care-list">
              {careTasks.map((task) => (
                <label key={task.id} className="board-care-item">
                  <span className="board-care-label">
                    <input
                      type="checkbox"
                      checked={task.done}
                      onChange={() => toggleCareTask(task.id)}
                    />
                    <span className={task.done ? 'board-care-done' : ''}>{task.text}</span>
                  </span>
                  <span className="board-care-time">{task.time}</span>
                </label>
              ))}
            </div>
          </section>
        </div>
      </div>
    </Page>
  )
}

export default Boarding
