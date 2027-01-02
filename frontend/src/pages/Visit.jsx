import { useRef, useState } from 'react'
import Page from '../components/Page.jsx'
import './Visit.css'

const EAR_DROPS_ITEM = {
  id: 'ear-drops',
  name: 'Ear Drops',
  dose: '2 drops each ear, twice daily for 7 days',
  qty: 1,
  stock: 24,
}

const VACCINE_DETAILS = {
  '7-in-1': {
    dose: 'Dose 1 of 3.',
    next: 'Next due 24 Jan 2027, set automatically.',
  },
  Rabies: {
    dose: 'Dose 1 of 1.',
    next: 'Booster due 3 Jan 2028, set automatically.',
  },
  DHPPiL: {
    dose: 'Dose 2 of 3.',
    next: 'Next due 24 Jan 2027, set automatically.',
  },
  None: null,
}

const ALLOWED_VACCINES = Object.keys(VACCINE_DETAILS)
const WEIGHT_PATTERN = /^\d+(\.\d{1,2})?$/
const SYMPTOMS_PATTERN = /^[a-zA-Z\s,.\-'/()]+$/

const INITIAL_VISITS = [
  {
    id: 'bruno',
    slotLabel: '10:00 Bruno',
    petName: 'Bruno',
    petMeta: 'Labrador dog, 3 years, friendly. Owner: Priya Patel',
    allergies: 'penicillin',
    weights: [
      { label: '14 Oct', value: 27.6 },
      { label: '22 Nov', value: 28.4 },
    ],
    history: 'Visited 22 Nov for ear irritation. Completed 7-day Ear Drops course.',
    symptoms: 'Mild scratching near left ear',
    weightKg: '28.5',
    diagnosis: 'Mild ear redness, otherwise healthy. Recheck in 14 days.',
    medicines: [
      {
        id: 'deworming-bruno',
        name: 'Deworming Tablet',
        dose: '1 tablet today',
        qty: 1,
        stock: 130,
      },
    ],
    vaccine: 'None',
    completed: false,
  },
  {
    id: 'chiku',
    slotLabel: '10:20 Chiku',
    petName: 'Chiku',
    petMeta: 'Indie dog, 2 months, calm. Owner: Yash Solanki',
    allergies: 'none known',
    weights: [{ label: '2 Jan', value: 3.2 }],
    history: 'First visit. Details came from the enquiry on 2 January.',
    symptoms: 'None, first check-up',
    weightKg: '3.5',
    diagnosis: 'Healthy puppy. Start vaccination course.',
    medicines: [
      {
        id: 'deworming-chiku',
        name: 'Deworming Tablet',
        dose: '1 tablet today, 1 in 14 days',
        qty: 2,
        stock: 130,
      },
    ],
    vaccine: '7-in-1',
    completed: false,
  },
]

function validateVisit(visit) {
  const errors = {}

  const symptoms = visit.symptoms.trim()
  if (!symptoms) {
    errors.symptoms = "Enter symptoms (or 'None' for a check-up)."
  } else if (symptoms.length < 3) {
    errors.symptoms = 'Enter at least 3 characters.'
  } else if (symptoms.length > 120) {
    errors.symptoms = 'Keep symptoms under 120 characters.'
  } else if (/\d/.test(symptoms)) {
    errors.symptoms = 'Numbers are not allowed.'
  } else if (!SYMPTOMS_PATTERN.test(symptoms)) {
    errors.symptoms = 'Enter text only.'
  }

  const weightText = visit.weightKg.trim()
  if (!weightText) {
    errors.weightKg = 'Enter weight in kg.'
  } else if (!WEIGHT_PATTERN.test(weightText)) {
    errors.weightKg = 'Use a valid number (max 2 decimals).'
  } else {
    const num = Number(weightText)
    if (num < 0.1 || num > 120) {
      errors.weightKg = 'Weight must be between 0.1 and 120 kg.'
    }
  }

  const diagnosis = visit.diagnosis.trim()
  if (!diagnosis) {
    errors.diagnosis = 'Enter a diagnosis before completing.'
  } else if (diagnosis.length < 5) {
    errors.diagnosis = 'Diagnosis must be at least 5 characters.'
  } else if (diagnosis.length > 500) {
    errors.diagnosis = 'Keep diagnosis under 500 characters.'
  }

  if (!ALLOWED_VACCINES.includes(visit.vaccine)) {
    errors.vaccine = 'Select a valid vaccine option.'
  }

  const stockIssue = visit.medicines.find((med) => med.qty < 1 || med.qty > med.stock)
  if (stockIssue) {
    errors.medicines = `${stockIssue.name} quantity exceeds available stock (${stockIssue.stock}).`
  }

  return errors
}

// Design: docs/design/3-vet-visit.png
function Visit() {
  const [visits, setVisits] = useState(INITIAL_VISITS)
  const [activeId, setActiveId] = useState('chiku')
  const [touchedByVisit, setTouchedByVisit] = useState({})
  const [submittedByVisit, setSubmittedByVisit] = useState({})

  const symptomsRef = useRef(null)
  const weightRef = useRef(null)
  const diagnosisRef = useRef(null)
  const vaccineRef = useRef(null)

  const visit = visits.find((v) => v.id === activeId) || visits[0]
  const touched = touchedByVisit[visit.id] || {}
  const submitted = Boolean(submittedByVisit[visit.id])
  const errors = validateVisit(visit)

  const showError = (field) => Boolean((touched[field] || submitted) && errors[field])

  const updateVisit = (patch) => {
    setVisits((prev) => prev.map((item) => (item.id === visit.id ? { ...item, ...patch } : item)))
  }

  const markTouched = (field) => {
    setTouchedByVisit((prev) => ({
      ...prev,
      [visit.id]: { ...prev[visit.id], [field]: true },
    }))
  }

  const hasEarDrops = visit.medicines.some((med) => med.id === EAR_DROPS_ITEM.id)

  const handleAddEarDrops = () => {
    if (hasEarDrops || visit.completed) return
    updateVisit({ medicines: [...visit.medicines, EAR_DROPS_ITEM] })
  }

  const handleRemoveMedicine = (medId) => {
    if (visit.completed) return
    updateVisit({ medicines: visit.medicines.filter((med) => med.id !== medId) })
  }

  const handleSubmit = (e) => {
    e.preventDefault()

    if (visit.completed) {
      updateVisit({ completed: false })
      setSubmittedByVisit((prev) => ({ ...prev, [visit.id]: false }))
      return
    }

    setSubmittedByVisit((prev) => ({ ...prev, [visit.id]: true }))

    if (Object.keys(errors).length > 0) {
      const refMap = {
        symptoms: symptomsRef,
        weightKg: weightRef,
        diagnosis: diagnosisRef,
        vaccine: vaccineRef,
      }
      const firstInvalid = ['symptoms', 'weightKg', 'diagnosis', 'vaccine'].find(
        (key) => errors[key],
      )
      if (firstInvalid && refMap[firstInvalid].current) {
        refMap[firstInvalid].current.focus()
      }
      return
    }

    const parsedWeight = Number(visit.weightKg.trim())
    const nextWeights = visit.weights.some((w) => w.label === '3 Jan')
      ? visit.weights.map((w) => (w.label === '3 Jan' ? { ...w, value: parsedWeight } : w))
      : [...visit.weights, { label: '3 Jan', value: parsedWeight }]

    updateVisit({
      symptoms: visit.symptoms.trim(),
      weightKg: String(parsedWeight),
      diagnosis: visit.diagnosis.trim(),
      weights: nextWeights,
      completed: true,
    })
  }

  const maxWeight = Math.max(...visit.weights.map((w) => w.value), 1)
  const vaccineInfo = VACCINE_DETAILS[visit.vaccine]
  const hasVisibleErrors = submitted && Object.keys(errors).length > 0

  return (
    <Page
      title="Vet visit"
      subtitle="Dr. Asha Mehta, Sunday 3 January"
      actions={visits.map((slot) => (
        <button
          key={slot.id}
          type="button"
          className={`visit-slot-btn${slot.id === visit.id ? ' active' : ''}`}
          aria-pressed={slot.id === visit.id}
          onClick={() => setActiveId(slot.id)}
        >
          {slot.slotLabel}
        </button>
      ))}
    >
      <div className="visit-columns">
        <section className="card visit-card" aria-label="Patient summary">
          <div className="visit-pet-header">
            <h2>{visit.petName}</h2>
            <p className="muted">{visit.petMeta}</p>
          </div>

          <div className="visit-allergy-box">
            <strong>Allergies:</strong> {visit.allergies}
          </div>

          <div className="visit-section">
            <h3 className="visit-section-title">Weight</h3>
            <div
              className="visit-weight-chart"
              role="img"
              aria-label={`Weight history for ${visit.petName}`}
            >
              {visit.weights.map((entry) => {
                const barHeight =
                  visit.weights.length === 1
                    ? 34
                    : Math.max(24, Math.round((entry.value / maxWeight) * 70))
                return (
                  <div className="visit-weight-bar-group" key={entry.label}>
                    <span className="visit-weight-value">{entry.value}</span>
                    <div className="visit-weight-bar" style={{ height: `${barHeight}px` }} />
                    <span className="visit-weight-label">{entry.label}</span>
                  </div>
                )
              })}
            </div>
          </div>

          <div className="visit-section">
            <h3 className="visit-section-title">Past visits and prescriptions</h3>
            <p className="visit-history-text">{visit.history}</p>
          </div>
        </section>

        <section className="card visit-card visit-card--notes" aria-label="Today's notes">
          <h2 className="visit-notes-title">Today&apos;s notes</h2>

          <form className="visit-form" onSubmit={handleSubmit} noValidate>
            <div className="visit-row-two">
              <label
                className={`field visit-field${showError('symptoms') ? ' has-error' : ''}`}
              >
                <span>
                  Symptoms <span className="visit-required-star" aria-hidden="true">*</span>
                </span>
                <input
                  ref={symptomsRef}
                  type="text"
                  maxLength={120}
                  disabled={visit.completed}
                  aria-required="true"
                  aria-invalid={showError('symptoms')}
                  aria-describedby={showError('symptoms') ? 'visit-symptoms-error' : undefined}
                  value={visit.symptoms}
                  onBlur={() => markTouched('symptoms')}
                  onChange={(e) => {
                    const value = e.target.value
                    updateVisit({ symptoms: value })
                    if (/\d/.test(value)) {
                      markTouched('symptoms')
                    }
                  }}
                />
                {showError('symptoms') && (
                  <span id="visit-symptoms-error" className="visit-field-error" role="alert">
                    {errors.symptoms}
                  </span>
                )}
              </label>

              <label
                className={`field visit-field${showError('weightKg') ? ' has-error' : ''}`}
              >
                <span>
                  Weight (kg) <span className="visit-required-star" aria-hidden="true">*</span>
                </span>
                <input
                  ref={weightRef}
                  type="text"
                  inputMode="decimal"
                  disabled={visit.completed}
                  aria-required="true"
                  aria-invalid={showError('weightKg')}
                  aria-describedby={showError('weightKg') ? 'visit-weight-error' : undefined}
                  value={visit.weightKg}
                  onBlur={() => markTouched('weightKg')}
                  onChange={(e) => updateVisit({ weightKg: e.target.value })}
                />
                {showError('weightKg') && (
                  <span id="visit-weight-error" className="visit-field-error" role="alert">
                    {errors.weightKg}
                  </span>
                )}
              </label>
            </div>

            <label className={`field visit-field${showError('diagnosis') ? ' has-error' : ''}`}>
              <span>
                Diagnosis <span className="visit-required-star" aria-hidden="true">*</span>
              </span>
              <textarea
                ref={diagnosisRef}
                maxLength={500}
                disabled={visit.completed}
                aria-required="true"
                aria-invalid={showError('diagnosis')}
                aria-describedby={showError('diagnosis') ? 'visit-diagnosis-error' : undefined}
                value={visit.diagnosis}
                onBlur={() => markTouched('diagnosis')}
                onChange={(e) => updateVisit({ diagnosis: e.target.value })}
              />
              {showError('diagnosis') && (
                <span id="visit-diagnosis-error" className="visit-field-error" role="alert">
                  {errors.diagnosis}
                </span>
              )}
            </label>

            <div className="visit-section">
              <h3 className="visit-section-title">Medicines</h3>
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
                    {visit.medicines.map((med) => (
                      <tr key={med.id}>
                        <th scope="row" className="visit-med-name">
                          {med.name}
                          {med.id === EAR_DROPS_ITEM.id && (
                            <button
                              type="button"
                              className="visit-med-remove"
                              disabled={visit.completed}
                              onClick={() => handleRemoveMedicine(med.id)}
                            >
                              Remove
                            </button>
                          )}
                        </th>
                        <td>{med.dose}</td>
                        <td className="visit-med-qty">{med.qty}</td>
                        <td className="visit-med-stock">{med.stock}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {submitted && errors.medicines && (
                <span className="visit-field-error" role="alert">
                  {errors.medicines}
                </span>
              )}

              {!hasEarDrops && (
                <button
                  type="button"
                  className="btn-secondary visit-left-btn"
                  disabled={visit.completed}
                  onClick={handleAddEarDrops}
                >
                  Add Ear Drops
                </button>
              )}
            </div>

            <div className="visit-section">
              <h3 className="visit-section-title">Vaccine given today</h3>
              <div className="visit-vaccine-row">
                <label className={`field visit-field${showError('vaccine') ? ' has-error' : ''}`}>
                  Vaccine
                  <select
                    ref={vaccineRef}
                    disabled={visit.completed}
                    aria-invalid={showError('vaccine')}
                    aria-describedby={showError('vaccine') ? 'visit-vaccine-error' : undefined}
                    value={visit.vaccine}
                    onBlur={() => markTouched('vaccine')}
                    onChange={(e) => updateVisit({ vaccine: e.target.value })}
                  >
                    {ALLOWED_VACCINES.map((name) => (
                      <option key={name} value={name}>
                        {name}
                      </option>
                    ))}
                  </select>
                  {showError('vaccine') && (
                    <span id="visit-vaccine-error" className="visit-field-error" role="alert">
                      {errors.vaccine}
                    </span>
                  )}
                </label>

                {vaccineInfo && (
                  <div className="notice ok visit-vaccine-notice" role="status">
                    <strong>{vaccineInfo.dose}</strong> {vaccineInfo.next}
                  </div>
                )}
              </div>
            </div>

            <div className="visit-footer">
              <button
                type="submit"
                className={`${visit.completed ? 'btn-secondary' : 'btn'} visit-submit-btn`}
              >
                {visit.completed ? 'Reopen visit' : 'Complete visit'}
              </button>

              {visit.completed && (
                <div className="notice ok visit-status-notice" role="status">
                  <strong>Visit completed.</strong> {visit.petName}&apos;s notes are saved for this
                  session.
                </div>
              )}

              {!visit.completed && hasVisibleErrors && (
                <div className="notice bad visit-status-notice" role="alert">
                  Please fix the highlighted fields.
                </div>
              )}
            </div>
          </form>
        </section>
      </div>
    </Page>
  )
}

export default Visit
