import { useState } from 'react'
import { Link } from 'react-router-dom'
import EnquiryFields from '../components/EnquiryFields.jsx'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import { emptyEnquiry, SOURCES, STATUSES, toValues } from '../enquiry.js'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import { call } from '../odoo.js'
import './Enquiries.css'

const filters = { all: 'All', ...STATUSES }

function Enquiries() {
  const { data, error, reload } = useLoad(() =>
    Promise.all([call('crm.lead', 'enquiries'), call('pashu.app', 'options')]),
  )
  const [enquiries = [], options = []] = data || []
  const [activeFilter, setActiveFilter] = useState('all')
  const [form, setForm] = useState(null) // null while the form is closed
  const saving = useAction()

  const inFilter = (filter) => enquiries.filter((enquiry) => filter === 'all' || enquiry.status === filter)

  function saveEnquiry(event) {
    event.preventDefault()
    saving.run(async () => {
      await call('crm.lead', 'save_enquiry', [toValues(form)])
      setActiveFilter('all')
      setForm(null)
      reload()
    })
  }

  return (
    <Page
      title="Enquiries"
      subtitle="Calls, walk-ins and WhatsApp messages in one list"
      actions={
        <>
          <Link className="btn emergency-btn" to="/appointments?emergency=1">
            Emergency walk-in
          </Link>
          <button type="button" className="btn enquiries-new-button" onClick={() => setForm(emptyEnquiry)}>
            New enquiry
          </button>
        </>
      }
    >
      <Messages error={error} isReady={Boolean(data)} />
      {data && (
        <div className={`enquiries-content${form ? ' has-form' : ''}`}>
          <section className="card enquiry-list-card" aria-label="Enquiry list">
            <div className="enquiry-filters" role="group" aria-label="Filter enquiries">
              {Object.entries(filters).map(([filter, label]) => (
                <button
                  type="button"
                  key={filter}
                  className={`enquiry-filter${activeFilter === filter ? ' is-active' : ''}`}
                  aria-pressed={activeFilter === filter}
                  onClick={() => setActiveFilter(filter)}
                >
                  {label} ({inFilter(filter).length})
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
                  {inFilter(activeFilter).map((enquiry) => (
                    <tr key={enquiry.id}>
                      <td>
                        <Link className="owner-link" to={`/booking-details/${enquiry.id}`}>
                          {enquiry.contact_name || 'No name'}
                        </Link>
                        <span className="owner-phone">{enquiry.phone}</span>
                      </td>
                      <td>
                        <span>{enquiry.pet_name || 'Not given'}</span>
                        {enquiry.pet_breed && <span className="pet-breed">{enquiry.pet_breed}</span>}
                      </td>
                      <td>{enquiry.service || 'Not given'}</td>
                      <td>{SOURCES[enquiry.enquiry_source]}</td>
                      <td>
                        <span className={`enquiry-status status-${STATUSES[enquiry.status].toLowerCase()}`}>
                          {STATUSES[enquiry.status]}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {inFilter(activeFilter).length === 0 && (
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

          {form && (
            <section className="card enquiry-side-card enquiry-form-card">
              <h2>New enquiry</h2>
              <form className="enquiry-form" onSubmit={saveEnquiry}>
                <div className="enquiry-form-grid">
                  <EnquiryFields form={form} onChange={setForm} options={options} />
                </div>
                <label className="field">
                  Notes
                  <textarea
                    rows="3"
                    value={form.notes}
                    onChange={(event) => setForm({ ...form, notes: event.target.value })}
                  />
                </label>
                <Messages error={saving.error} />
                <div className="enquiry-form-actions">
                  <button type="submit" className="btn" disabled={saving.isBusy}>
                    Save
                  </button>
                  <button type="button" className="btn-secondary" onClick={() => setForm(null)}>
                    Cancel
                  </button>
                </div>
              </form>
            </section>
          )}
        </div>
      )}
    </Page>
  )
}

export default Enquiries
