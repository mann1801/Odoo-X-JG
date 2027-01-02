import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import Pager from '../components/Pager.jsx'
import ParentLogin from '../components/ParentLogin.jsx'
import PetFiles from '../components/PetFiles.jsx'
import useSession from '../context/useSession.js'
import { capital, plural, shortDay } from '../format.js'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import usePages from '../hooks/usePages.js'
import { call, list } from '../odoo.js'
import './Pets.css'

// Visits, vaccines and stays in one list, newest first
function getHistory(card) {
  return [
    ...card.visits.map((visit) => ({
      key: `visit ${visit.id}`,
      day: visit.day,
      text: [
        `${visit.vet}: ${visit.diagnosis || 'visit'}`,
        ...visit.medicines.map((medicine) => `${medicine.name}, ${medicine.dosage}`),
      ].join('. '),
    })),
    ...card.vaccines.map((vaccine) => ({
      key: `vaccine ${vaccine.id}`,
      day: vaccine.given_on,
      text: `${vaccine.vaccine}, ${vaccine.dose.toLowerCase()}${vaccine.next_due_on ? `. Next due ${shortDay(vaccine.next_due_on)}` : ''}`,
    })),
    ...card.stays.map((stay) => ({
      key: `stay ${stay.id}`,
      day: stay.check_in,
      text: `Boarding until ${shortDay(stay.check_out)}, kennel ${stay.kennel}, ${capital(stay.state).toLowerCase()}`,
    })),
  ].sort((a, b) => b.day.localeCompare(a.day))
}

function EditPet({ card, onSaved, onCancel }) {
  const [form, setForm] = useState({
    breed: card.breed || '',
    weight_kg: card.weight_kg || '',
    temperament: card.temperament,
    allergies: card.allergies || '',
  })
  const saving = useAction()
  const input = (name) => ({
    value: form[name],
    onChange: (event) => setForm({ ...form, [name]: event.target.value }),
  })

  function save(event) {
    event.preventDefault()
    saving.run(async () => {
      const values = { ...form, weight_kg: Number(form.weight_kg) || 0, allergies: form.allergies.trim() || false }
      await call('pashu.pet', 'write', [[card.id], values])
      onSaved()
    })
  }

  return (
    <form className="pets-section" onSubmit={save}>
      <div className="pets-meta-grid">
        <label className="field">
          Breed
          <input type="text" {...input('breed')} />
        </label>
        <label className="field">
          Weight (kg)
          <input type="number" min="0" max="120" step="any" {...input('weight_kg')} />
        </label>
        <label className="field">
          Temperament
          <select {...input('temperament')}>
            <option value="calm">Calm</option>
            <option value="anxious">Anxious</option>
            <option value="reactive">Reactive</option>
          </select>
        </label>
        <label className="field">
          Allergies
          <input type="text" {...input('allergies')} />
        </label>
      </div>
      <Messages error={saving.error} />
      <div className="pets-detail-actions">
        <button type="submit" className="btn pets-action-btn" disabled={saving.isBusy}>
          Save
        </button>
        <button type="button" className="btn-secondary pets-action-btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}

function PetDetails({ petId, onSaved }) {
  const { can } = useSession()
  const [isEditing, setEditing] = useState(false)
  const { data, error, reload } = useLoad(async () => {
    const card = await call('pashu.pet', 'health_card', [[petId]])
    const family = await list('pashu.pet', ['name'], [['owner_id', '=', card.owner.id]])
    return { card, family }
  }, petId)

  const history = data ? getHistory(data.card) : []
  const { shown, pager } = usePages(history)

  if (!data) {
    return (
      <section className="card pets-card pets-detail-card">
        <Messages error={error} isReady={false} />
      </section>
    )
  }
  const { card, family } = data
  const facts = [
    ['Temperament', capital(card.temperament)],
    ['Allergies', card.allergies || 'None known'],
    ['Wellness Plan', card.wellness_plan_until ? `Until ${shortDay(card.wellness_plan_until)}` : 'No'],
    ['Next vaccine', card.next_vaccine ? `${card.next_vaccine.vaccine}, ${shortDay(card.next_vaccine.due_on)}` : 'None due'],
    [
      'Next appointment',
      card.next_appointment ? `${shortDay(card.next_appointment.day)}, ${card.next_appointment.time}` : 'None',
    ],
    ['Usual vet', card.usual_vet || 'None'],
  ]

  return (
    <section className="card pets-card pets-detail-card" aria-label="Pet details">
      <div className="pets-detail-head">
        <div className="pets-detail-who">
          {card.photo_url && <img className="pets-photo" src={card.photo_url} alt={card.name} />}
          <div className="pets-detail-title-group">
            <h2>{card.name}</h2>
            <p className="muted">
              {[card.breed || capital(card.species), card.age, card.weight_kg && `${card.weight_kg} kg`]
                .filter(Boolean)
                .join(', ')}
            </p>
          </div>
        </div>
        <div className="pets-detail-actions">
          {can('front_desk', 'vet') && (
            <Link className="btn pets-action-btn" to={`/appointments?pet=${card.id}`}>
              Book visit
            </Link>
          )}
          {can('front_desk') && (
            <Link className="btn-secondary pets-action-btn" to={`/boarding?pet=${card.id}`}>
              Book stay
            </Link>
          )}
          {can('front_desk', 'vet') && !isEditing && (
            <button type="button" className="btn-secondary pets-action-btn" onClick={() => setEditing(true)}>
              Edit
            </button>
          )}
          <Link className="btn-secondary pets-action-btn" to={`/health-card/${card.id}`}>
            Health card
          </Link>
        </div>
      </div>

      {isEditing ? (
        <EditPet
          card={card}
          onCancel={() => setEditing(false)}
          onSaved={() => {
            setEditing(false)
            reload()
            onSaved()
          }}
        />
      ) : (
        <div className="pets-meta-grid">
          {facts.map(([label, value]) => (
            <div className="pets-meta-item" key={label}>
              <span className="pets-meta-label">{label}</span>
              <span className="pets-meta-value">{value}</span>
            </div>
          ))}
        </div>
      )}

      <div className="pets-section">
        <h3 className="pets-section-title">Family</h3>
        <p className="pets-family-text">
          {card.owner.name}, {card.owner.phone || 'no phone'}. Pets: {family.map((pet) => pet.name).join(', ')}
        </p>
        {can('front_desk') && <ParentLogin key={card.owner.id} owner={card.owner} />}
      </div>

      <PetFiles card={card} canEdit={can('front_desk', 'vet')} onSaved={reload} />

      <div className="pets-section">
        <h3 className="pets-section-title">Full history</h3>
        <div className="pets-history-list">
          {shown.map((entry) => (
            <div className="pets-history-row" key={entry.key}>
              <span className="pets-history-date">{shortDay(entry.day)}</span>
              <span className="pets-history-text">{entry.text}</span>
            </div>
          ))}
          {history.length === 0 && <p className="muted">Nothing yet.</p>}
        </div>
        <Pager {...pager} label="Pages of history" />
      </div>
    </section>
  )
}

// Design: docs/design/pets.png
function Pets() {
  const navigate = useNavigate()
  const askedId = Number(useParams().petId) || null
  const [search, setSearch] = useState('')
  const text = search.trim()
  const [page, setPage] = useState(1)
  const { data, error, reload } = useLoad(() => call('pashu.pet', 'find_pets', [text, page]), `${page} ${text}`, {
    keep: true,
  })
  const pets = data?.rows
  const find = (value) => {
    setSearch(value)
    setPage(1)
  }
  const activeId = askedId || pets?.[0]?.id

  return (
    <Page title="Pets and owners" subtitle={pets ? `Search by pet, owner or phone. ${plural(data.total, 'pet')} found.` : ''}>
      <div className="pets-columns">
        <section className="card pets-card" aria-label="Pet directory">
          <label className="field pets-search-field">
            Search
            <input type="search" maxLength={60} value={search} onChange={(event) => find(event.target.value)} />
          </label>
          <Messages error={error} isReady={Boolean(pets)} />
          <div className="pets-list">
            {pets?.map((pet) => (
              <button
                key={pet.id}
                type="button"
                aria-pressed={pet.id === activeId}
                className={`pets-list-item${pet.id === activeId ? ' active' : ''}`}
                onClick={() => navigate(`/pets/${pet.id}`, { replace: true })}
              >
                <span className="pets-list-primary">
                  <span className="pets-list-name">{pet.name}</span>
                  <span className="pets-list-breed">{pet.breed || capital(pet.species)}</span>
                </span>
                <span className="pets-list-owner">{pet.owner}</span>
              </button>
            ))}
            {pets?.length === 0 && (
              <div className="pets-empty" role="status">
                <span>No pets or owners match &ldquo;{text}&rdquo;. New pets start as an enquiry.</span>
                <button type="button" className="pets-clear-btn" onClick={() => find('')}>
                  Clear search
                </button>
              </div>
            )}
          </div>
          {data && <Pager {...data} onPage={setPage} />}
        </section>
        {activeId && <PetDetails key={activeId} petId={activeId} onSaved={reload} />}
      </div>
    </Page>
  )
}

export default Pets
