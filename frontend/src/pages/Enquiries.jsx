import { useMemo, useState } from 'react'
import Page from '../components/Page.jsx'
import './Enquiries.css'

const initialEnquiries = [
  {
    id: 1,
    owner: 'Yash Solanki',
    phone: '90000 00099',
    pet: 'Chiku',
    breed: 'Indie',
    wants: 'Vet consultation',
    source: 'Call',
    status: 'New',
    age: '2 months',
    weight: '3.2 kg',
    temperament: 'Calm',
    allergies: 'None known',
    notes: 'Newly adopted, asking about first vaccinations.',
  },
  {
    id: 2,
    owner: 'Arjun Desai',
    phone: '90000 00002',
    pet: 'Goldie',
    breed: 'Golden Retriever',
    wants: 'Boarding',
    source: 'Walk-in',
    status: 'Converted',
    age: '',
    weight: '',
    temperament: '',
    allergies: '',
    notes: '',
  },
  {
    id: 3,
    owner: 'Sneha Rao',
    phone: '90000 00007',
    pet: 'Coco',
    breed: 'Pug',
    wants: 'Full grooming',
    source: 'WhatsApp',
    status: 'Converted',
    age: '',
    weight: '',
    temperament: '',
    allergies: '',
    notes: '',
  },
  {
    id: 4,
    owner: 'Priya Nair',
    phone: '90000 00005',
    pet: 'Misty',
    breed: 'Persian',
    wants: 'Boarding',
    source: 'Call',
    status: 'Converted',
    age: '',
    weight: '',
    temperament: '',
    allergies: '',
    notes: '',
  },
  {
    id: 5,
    owner: 'Caller 3',
    phone: '91000 00003',
    pet: 'Not given',
    breed: '',
    wants: 'Full grooming',
    source: 'Call',
    status: 'Lost',
    age: '',
    weight: '',
    temperament: '',
    allergies: '',
    notes: '',
  },
]

const filters = ['All', 'New', 'Converted', 'Lost']
const emptyForm = {
  owner: '',
  phone: '',
  pet: '',
  breed: '',
  age: '',
  weight: '',
  temperament: '',
  allergies: '',
  wants: '',
  source: '',
  notes: '',
}

function Enquiries() {
  const [enquiries, setEnquiries] = useState(initialEnquiries)
  const [activeFilter, setActiveFilter] = useState('All')
  const [selectedId, setSelectedId] = useState(1)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState(emptyForm)

  const counts = useMemo(
    () =>
      enquiries.reduce(
        (result, enquiry) => {
          result.All += 1
          result[enquiry.status] += 1
          return result
        },
        { All: 0, New: 0, Converted: 0, Lost: 0 },
      ),
    [enquiries],
  )

  const visibleEnquiries =
    activeFilter === 'All' ? enquiries : enquiries.filter((enquiry) => enquiry.status === activeFilter)
  const selectedEnquiry = enquiries.find((enquiry) => enquiry.id === selectedId)

  function openForm() {
    setForm(emptyForm)
    setShowForm(true)
  }

  function closeForm() {
    setForm(emptyForm)
    setShowForm(false)
  }

  function updateForm(event) {
    const { name, value } = event.target
    const validatedValue =
      name === 'owner' || name === 'pet'
        ? value.replace(/[^A-Za-z ]/g, '').replace(/ {2,}/g, ' ')
        : name === 'phone'
          ? value.replace(/\D/g, '').slice(0, 10)
          : value
    setForm((current) => ({ ...current, [name]: validatedValue }))
  }

  function saveEnquiry(event) {
    event.preventDefault()
    const newEnquiry = {
      ...form,
      id: Date.now(),
      owner: form.owner.trim(),
      phone: form.phone,
      pet: form.pet.trim(),
      status: 'New',
    }
    setEnquiries((current) => [...current, newEnquiry])
    setSelectedId(newEnquiry.id)
    setActiveFilter('All')
    closeForm()
  }

  function updateStatus(status) {
    setEnquiries((current) =>
      current.map((enquiry) => (enquiry.id === selectedId ? { ...enquiry, status } : enquiry)),
    )
  }

  function field(name, label, options) {
    const required = ['owner', 'phone', 'pet', 'wants', 'source'].includes(name)
    return (
      <label className="field" key={name}>
        <span>
          {label}
          {required && (
            <span className="required-mark" aria-label="required">
              {' '}*
            </span>
          )}
        </span>
        {options ? (
          <select name={name} value={form[name]} onChange={updateForm} required={required}>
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
            type="text"
            value={form[name]}
            onChange={updateForm}
            required={required}
            pattern={
              name === 'phone'
                ? '[0-9]{10}'
                : name === 'owner' || name === 'pet'
                  ? '(?=.*[A-Za-z])[A-Za-z ]+'
                  : undefined
            }
            title={
              name === 'phone'
                ? 'Enter exactly 10 digits.'
                : name === 'owner' || name === 'pet'
                  ? 'Use letters and spaces only.'
                  : undefined
            }
            inputMode={name === 'phone' ? 'numeric' : undefined}
          />
        )}
      </label>
    )
  }

  return (
    <Page
      title="Enquiries"
      subtitle="Calls, walk-ins and WhatsApp messages in one list"
      actions={
        <button type="button" className="btn enquiries-new-button" onClick={openForm}>
          New enquiry
        </button>
      }
    >
      <div className="enquiries-content">
        <section className="card enquiry-list-card" aria-label="Enquiry list">
          <div className="enquiry-filters" role="group" aria-label="Filter enquiries">
            {filters.map((filter) => (
              <button
                type="button"
                key={filter}
                className={`enquiry-filter${activeFilter === filter ? ' is-active' : ''}`}
                aria-pressed={activeFilter === filter}
                onClick={() => setActiveFilter(filter)}
              >
                {filter} ({counts[filter]})
              </button>
            ))}
          </div>
          <div className="table-scroll enquiry-table-scroll">
            <table className="enquiry-table">
              <thead>
                <tr>
                  <th scope="col">Owner</th>
                  <th scope="col">Pet</th>
                  <th scope="col">Wants</th>
                  <th scope="col">Source</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {visibleEnquiries.map((enquiry) => (
                  <tr key={enquiry.id} className={selectedId === enquiry.id ? 'is-selected' : ''}>
                    <td>
                      <button
                        type="button"
                        className="owner-link"
                        onClick={() => {
                          setSelectedId(enquiry.id)
                          setShowForm(false)
                        }}
                      >
                        {enquiry.owner}
                      </button>
                      <span className="owner-phone">{enquiry.phone}</span>
                    </td>
                    <td>
                      <span>{enquiry.pet}</span>
                      {enquiry.breed && <span className="pet-breed">{enquiry.breed}</span>}
                    </td>
                    <td>{enquiry.wants}</td>
                    <td>{enquiry.source}</td>
                    <td>
                      <span className={`enquiry-status status-${enquiry.status.toLowerCase()}`}>
                        {enquiry.status}
                      </span>
                    </td>
                  </tr>
                ))}
                {visibleEnquiries.length === 0 && (
                  <tr>
                    <td colSpan="5" className="empty-enquiries">
                      No enquiries in this filter.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        {showForm ? (
          <section className="card enquiry-side-card enquiry-form-card">
            <h2>New enquiry</h2>
            <form className="enquiry-form" onSubmit={saveEnquiry}>
              <div className="enquiry-form-grid">
                {field('owner', 'Owner name')}
                {field('phone', 'Phone number')}
                {field('pet', 'Pet name')}
                {field('breed', 'Breed')}
                {field('age', 'Age')}
                {field('weight', 'Weight')}
                {field('temperament', 'Temperament')}
                {field('allergies', 'Allergies')}
                {field('wants', 'Wants', ['Vet consultation', 'Boarding', 'Full grooming'])}
                {field('source', 'Source', ['Call', 'Walk-in', 'WhatsApp'])}
              </div>
              <label className="field">
                Notes
                <textarea name="notes" rows="3" value={form.notes} onChange={updateForm} />
              </label>
              <div className="enquiry-form-actions">
                <button type="submit" className="btn">
                  Save
                </button>
                <button type="button" className="btn-secondary" onClick={closeForm}>
                  Cancel
                </button>
              </div>
            </form>
          </section>
        ) : selectedEnquiry ? (
          <section className="card enquiry-side-card" aria-label="Selected enquiry details">
            <div className="enquiry-detail-heading">
              <h2>{selectedEnquiry.pet}</h2>
              <span className={`enquiry-status status-${selectedEnquiry.status.toLowerCase()}`}>
                {selectedEnquiry.status}
              </span>
            </div>
            <p className="enquiry-owner-line">
              {selectedEnquiry.owner}, {selectedEnquiry.phone}
            </p>
            <dl className="pet-details">
              <div>
                <dt>Breed</dt>
                <dd>{selectedEnquiry.breed || 'Not given'}</dd>
              </div>
              <div>
                <dt>Age</dt>
                <dd>{selectedEnquiry.age || 'Not given'}</dd>
              </div>
              <div>
                <dt>Weight</dt>
                <dd>{selectedEnquiry.weight || 'Not given'}</dd>
              </div>
              <div>
                <dt>Temperament</dt>
                <dd>{selectedEnquiry.temperament || 'Not given'}</dd>
              </div>
              <div>
                <dt>Allergies</dt>
                <dd>{selectedEnquiry.allergies || 'Not given'}</dd>
              </div>
              <div>
                <dt>Wants</dt>
                <dd>{selectedEnquiry.wants}</dd>
              </div>
            </dl>
            {selectedEnquiry.notes && <p className="enquiry-notes">{selectedEnquiry.notes}</p>}
            <div className="enquiry-detail-actions">
              <button
                type="button"
                className="btn"
                onClick={() => updateStatus('Converted')}
                disabled={selectedEnquiry.status === 'Converted'}
              >
                Convert to booking
              </button>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => updateStatus('Lost')}
                disabled={selectedEnquiry.status === 'Lost'}
              >
                Mark as lost
              </button>
            </div>
          </section>
        ) : (
          <section className="card enquiry-side-card enquiry-empty-detail">
            <p>Select an enquiry to see its details.</p>
          </section>
        )}
      </div>
    </Page>
  )
}

export default Enquiries
