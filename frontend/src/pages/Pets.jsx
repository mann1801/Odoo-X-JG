import { useMemo, useState } from 'react'
import Page from '../components/Page.jsx'
import './Pets.css'

const PETS = [
  {
    id: 'goldie',
    name: 'Goldie',
    breed: 'Golden Retriever',
    age: '3 years',
    weight: '30 kg',
    temperament: 'Calm',
    allergies: 'None known',
    wellnessPlan: 'Yes',
    owner: 'Arjun Desai',
    phone: '90000 00002',
    familyPets: 'Goldie, Sunny',
    history: [
      { date: '8 Jan', text: 'Boarding booked, 3 nights, kennel D1' },
      { date: '2 Jan', text: 'Wellness Plan bill, ₹4,440 still due' },
    ],
  },
  {
    id: 'sunny',
    name: 'Sunny',
    breed: 'Golden Retriever',
    age: '1 year',
    weight: '22 kg',
    temperament: 'Playful',
    allergies: 'Chicken meal',
    wellnessPlan: 'Yes',
    owner: 'Arjun Desai',
    phone: '90000 00002',
    familyPets: 'Goldie, Sunny',
    history: [
      { date: '28 Dec', text: 'Full grooming session completed' },
      { date: '15 Dec', text: 'Rabies booster given, next due Dec 2027' },
    ],
  },
  {
    id: 'bruno',
    name: 'Bruno',
    breed: 'Labrador',
    age: '3 years',
    weight: '28.5 kg',
    temperament: 'Friendly',
    allergies: 'Penicillin',
    wellnessPlan: 'No',
    owner: 'Nisha Patel',
    phone: '98250 11223',
    familyPets: 'Bruno',
    history: [
      { date: '3 Jan', text: 'Vet visit scheduled at 10:00 with Dr. Asha' },
      { date: '22 Nov', text: 'Ear irritation check-up, Ear Drops prescribed' },
    ],
  },
  {
    id: 'rocky',
    name: 'Rocky',
    breed: 'German Shepherd',
    age: '4 years',
    weight: '34 kg',
    temperament: 'Alert',
    allergies: 'None known',
    wellnessPlan: 'Yes',
    owner: 'Farah Khan',
    phone: '98791 44556',
    familyPets: 'Rocky',
    history: [
      { date: '29 Dec', text: 'Routine check-up and deworming tablet' },
      { date: '10 Nov', text: 'Boarding completed, 2 nights, kennel D3' },
    ],
  },
  {
    id: 'snoopy',
    name: 'Snoopy',
    breed: 'Beagle',
    age: '2 years',
    weight: '11 kg',
    temperament: 'Curious',
    allergies: 'Dust mites',
    wellnessPlan: 'No',
    owner: 'Dev Joshi',
    phone: '97123 77889',
    familyPets: 'Snoopy',
    history: [
      { date: '26 Dec', text: '7-in-1 vaccine dose 2 completed' },
      { date: '5 Dec', text: 'Bath and nail trim completed' },
    ],
  },
  {
    id: 'misty',
    name: 'Misty',
    breed: 'Persian cat',
    age: '2 years',
    weight: '4.2 kg',
    temperament: 'Shy',
    allergies: 'None known',
    wellnessPlan: 'Yes',
    owner: 'Priya Nair',
    phone: '99099 33445',
    familyPets: 'Misty',
    history: [
      { date: '30 Dec', text: 'Cat boarding enquiry for kennel C2' },
      { date: '12 Dec', text: 'FVRCP annual vaccination completed' },
    ],
  },
]

const SEARCH_PATTERN = /^[a-zA-Z0-9\s+\-'.]*$/

function validateSearch(value) {
  if (value.length > 60) {
    return 'Keep search under 60 characters.'
  }
  if (!SEARCH_PATTERN.test(value)) {
    return 'Use letters, numbers, or spaces only.'
  }
  return ''
}

// Design: docs/design/pets.png
function Pets() {
  const [search, setSearch] = useState('')
  const [selectedId, setSelectedId] = useState('goldie')

  const searchError = validateSearch(search)

  const filteredPets = useMemo(() => {
    const rawQuery = search.trim().toLowerCase()
    if (!rawQuery || searchError) return PETS

    const compactPhoneQuery = rawQuery.replace(/[\s+-]/g, '')

    return PETS.filter((pet) => {
      const compactPhone = pet.phone.replace(/[\s+-]/g, '').toLowerCase()
      return (
        pet.name.toLowerCase().includes(rawQuery) ||
        pet.breed.toLowerCase().includes(rawQuery) ||
        pet.owner.toLowerCase().includes(rawQuery) ||
        pet.phone.toLowerCase().includes(rawQuery) ||
        (compactPhoneQuery.length > 0 && compactPhone.includes(compactPhoneQuery))
      )
    })
  }, [search, searchError])

  const activePet =
    filteredPets.find((pet) => pet.id === selectedId) ||
    filteredPets[0] ||
    PETS.find((pet) => pet.id === selectedId) ||
    PETS[0]

  return (
    <Page title="Pets and owners" subtitle="Search by pet, owner or phone">
      <div className="pets-columns">
        <section className="card pets-card" aria-label="Pet directory">
          <label className={`field pets-search-field${searchError ? ' has-error' : ''}`}>
            Search
            <input
              type="text"
              maxLength={60}
              value={search}
              aria-invalid={Boolean(searchError)}
              aria-describedby={searchError ? 'pets-search-error' : undefined}
              onChange={(e) => setSearch(e.target.value)}
            />
            {searchError && (
              <span id="pets-search-error" className="pets-field-error" role="alert">
                {searchError}
              </span>
            )}
          </label>

          <div className="pets-list" role="listbox" aria-label="Pets">
            {filteredPets.length > 0 ? (
              filteredPets.map((pet) => {
                const isActive = pet.id === activePet.id
                return (
                  <button
                    key={pet.id}
                    type="button"
                    role="option"
                    aria-selected={isActive}
                    className={`pets-list-item${isActive ? ' active' : ''}`}
                    onClick={() => setSelectedId(pet.id)}
                  >
                    <span className="pets-list-primary">
                      <span className="pets-list-name">{pet.name}</span>
                      <span className="pets-list-breed">{pet.breed}</span>
                    </span>
                    <span className="pets-list-owner">{pet.owner}</span>
                  </button>
                )
              })
            ) : (
              <div className="pets-empty" role="status">
                <span>No pets or owners match &ldquo;{search.trim()}&rdquo;.</span>
                <button type="button" className="pets-clear-btn" onClick={() => setSearch('')}>
                  Clear search
                </button>
              </div>
            )}
          </div>
        </section>

        <section className="card pets-card pets-detail-card" aria-label="Pet details">
          <div className="pets-detail-head">
            <div className="pets-detail-title-group">
              <h2>{activePet.name}</h2>
              <p className="muted">
                {activePet.breed}, {activePet.age}, {activePet.weight}
              </p>
            </div>

            <div className="pets-detail-actions">
              <button type="button" className="btn pets-action-btn">
                Book visit
              </button>
              <button type="button" className="btn-secondary pets-action-btn">
                Book stay
              </button>
            </div>
          </div>

          <div className="pets-meta-grid">
            <div className="pets-meta-item">
              <span className="pets-meta-label">Temperament</span>
              <span className="pets-meta-value">{activePet.temperament}</span>
            </div>
            <div className="pets-meta-item">
              <span className="pets-meta-label">Allergies</span>
              <span className="pets-meta-value">{activePet.allergies}</span>
            </div>
            <div className="pets-meta-item">
              <span className="pets-meta-label">Wellness Plan</span>
              <span className="pets-meta-value">{activePet.wellnessPlan}</span>
            </div>
          </div>

          <div className="pets-section">
            <h3 className="pets-section-title">Family</h3>
            <p className="pets-family-text">
              {activePet.owner}, {activePet.phone}. Pets: {activePet.familyPets}
            </p>
          </div>

          <div className="pets-section">
            <h3 className="pets-section-title">Full history</h3>
            <div className="pets-history-list">
              {activePet.history.map((entry) => (
                <div className="pets-history-row" key={`${entry.date}-${entry.text}`}>
                  <span className="pets-history-date">{entry.date}</span>
                  <span className="pets-history-text">{entry.text}</span>
                </div>
              ))}
            </div>
          </div>
        </section>
      </div>
    </Page>
  )
}

export default Pets
