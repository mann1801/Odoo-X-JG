import Page from '../components/Page.jsx'
import './Appointments.css'

const TIME_SLOTS = [
  '9:00',
  '9:20',
  '9:40',
  '10:00',
  '10:20',
  '10:40',
  '11:00',
  '11:20',
  '11:40',
  '12:00',
  '12:20',
  '12:40',
]

const HOUR_LABELS = [
  { row: 1, label: '9:00' },
  { row: 4, label: '10:00' },
  { row: 7, label: '11:00' },
  { row: 10, label: '12:00' },
]

const STAFF_COLUMNS = [
  {
    id: 'asha',
    name: 'Dr. Asha',
    role: 'Vet',
    type: 'vet',
    bookings: [{ start: 4, span: 1, pet: 'Bruno', detail: 'Room 1', tone: 'vet' }],
  },
  {
    id: 'kabir',
    name: 'Dr. Kabir',
    role: 'Vet',
    type: 'away',
    status: 'On leave',
    bookings: [],
  },
  {
    id: 'tara',
    name: 'Dr. Tara',
    role: 'Vet',
    type: 'vet',
    bookings: [{ start: 4, span: 1, pet: 'Jimmy', detail: 'Room 2', tone: 'vet' }],
  },
  {
    id: 'meena',
    name: 'Meena',
    role: 'Senior groomer',
    type: 'groomer',
    bookings: [{ start: 10, span: 3, pet: 'Rocky', detail: '12:00 to 1:00', tone: 'groom' }],
  },
  {
    id: 'ravi',
    name: 'Ravi',
    role: 'Groomer',
    type: 'away',
    status: 'Off sick',
    bookings: [{ start: 7, span: 3, pet: 'Daisy', detail: '11:00 to 12:00', tone: 'alert' }],
  },
  {
    id: 'sonal',
    name: 'Sonal',
    role: 'Groomer',
    type: 'groomer',
    bookings: [],
  },
  {
    id: 'imran',
    name: 'Imran',
    role: 'Groomer',
    type: 'groomer',
    bookings: [],
  },
]

function StaffColumn({ staff }) {
  const occupiedRows = new Set()
  for (const booking of staff.bookings) {
    for (let i = 0; i < booking.span; i += 1) {
      occupiedRows.add(booking.start + i)
    }
  }

  return (
    <div className="appt-col">
      <div className="appt-col-head">
        <strong>{staff.name}</strong>
        <span>{staff.role}</span>
      </div>

      <div className={`appt-track${staff.type === 'away' ? ' appt-track--away' : ''}`}>
        {staff.status && <div className="appt-away-label">{staff.status}</div>}

        {staff.type === 'vet' &&
          TIME_SLOTS.map((time, index) => {
            const row = index + 1
            if (occupiedRows.has(row)) return null
            return (
              <button
                key={time}
                type="button"
                className="appt-slot"
                style={{ gridRow: row }}
                tabIndex={-1}
              >
                {time}
              </button>
            )
          })}

        {staff.bookings.map((booking) => (
          <div
            key={`${staff.id}-${booking.pet}-${booking.start}`}
            className={`appt-booking appt-booking--${booking.tone}`}
            style={{ gridRow: `${booking.start} / span ${booking.span}` }}
          >
            <strong>{booking.pet}</strong>
            <span>{booking.detail}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

// Design: docs/design/2-appointments.png (UI only)
function Appointments() {
  return (
    <Page
      title="Appointments"
      subtitle="Sunday 3 January 2027, open 9 AM to 8 PM. Showing the morning."
      actions={
        <button type="button" className="btn-secondary appt-header-btn" tabIndex={-1}>
          Back to enquiries
        </button>
      }
    >
      <div className="appt-layout">
        <section className="card appt-schedule-card" aria-label="Morning appointment schedule">
          <div className="appt-grid-scroll">
            <div className="appt-grid">
              <div className="appt-time-axis" aria-hidden="true">
                {HOUR_LABELS.map((item) => (
                  <span key={item.label} className="appt-time-label" style={{ gridRow: item.row }}>
                    {item.label}
                  </span>
                ))}
              </div>

              {STAFF_COLUMNS.map((staff) => (
                <StaffColumn key={staff.id} staff={staff} />
              ))}
            </div>
          </div>
        </section>

        <aside className="card appt-side-card" aria-label="Book a visit">
          <h2>Book a visit</h2>

          <label className="field">
            Pet
            <select
              className="appt-static-select"
              defaultValue="chiku"
              tabIndex={-1}
              aria-readonly="true"
            >
              <option value="chiku">Chiku, Yash Solanki</option>
            </select>
          </label>

          <label className="field">
            Service
            <select
              className="appt-static-select"
              defaultValue="consult"
              tabIndex={-1}
              aria-readonly="true"
            >
              <option value="consult">Vet consultation, 20 min</option>
            </select>
          </label>

          <p className="appt-note">
            Pick a free time in the schedule. The room is chosen for you.
          </p>

          <hr className="appt-divider" />

          <h2>Needs a new groomer</h2>

          <p className="appt-alert-text">
            Ravi is off sick. Daisy&apos;s 11:00 grooming has to move.
          </p>

          <button type="button" className="btn-secondary appt-action-btn" tabIndex={-1}>
            Move Daisy to Sonal
          </button>
        </aside>
      </div>
    </Page>
  )
}

export default Appointments
