import { Link, useLocation } from 'react-router-dom'
import Messages from '../components/Messages.jsx'
import Pager from '../components/Pager.jsx'
import useSession from '../context/useSession.js'
import { capital, longDay, shortDay } from '../format.js'
import useLoad from '../hooks/useLoad.js'
import usePages from '../hooks/usePages.js'
import { call } from '../odoo.js'
import './Parent.css'

const VACCINE = { ok: ['ok', 'Up to date'], due_soon: ['warn', 'Due soon'], overdue: ['bad', 'Overdue'] }

function Pet({ pet }) {
  const vaccine = pet.next_vaccine
  return (
    <section className="card">
      <div className="parent-pet">
        {pet.photo_url ? (
          <img className="parent-photo" src={pet.photo_url} alt="" />
        ) : (
          <span className="parent-photo" aria-hidden="true">
            {pet.name[0]}
          </span>
        )}
        <div>
          <h2>{pet.name}</h2>
          <p className="muted">{[pet.breed || capital(pet.species), pet.age].filter(Boolean).join(', ')}</p>
        </div>
      </div>
      {vaccine && (
        <p>
          {vaccine.vaccine}: {vaccine.status === 'overdue' ? 'was due' : 'next'} {shortDay(vaccine.due_on)}{' '}
          <span className={`chip ${VACCINE[vaccine.status][0]}`}>{VACCINE[vaccine.status][1]}</span>
        </p>
      )}
      <div className="parent-actions">
        <Link className="btn" to={`/book?pet=${pet.id}`}>
          Book a visit
        </Link>
        <Link className="btn-secondary" to={`/health-card/${pet.id}`}>
          Health card
        </Link>
      </div>
    </section>
  )
}

// The first screen of a pet parent, made for a phone
function ParentHome() {
  const { user, logOut } = useSession()
  const saved = useLocation().state?.saved // set after booking or moving
  const { data, error } = useLoad(() => call('pashu.parent', 'home'))
  const { shown, pager } = usePages(data?.appointments, 5)

  return (
    <div className="parent">
      <header className="parent-head">
        <div>
          <p>PashuMitra Pet Care</p>
          <h1>Hello, {user.name}</h1>
        </div>
        <button type="button" onClick={logOut}>
          Log out
        </button>
      </header>
      <main className="parent-body">
        {saved && (
          <div className="notice ok" role="status">
            {saved}
          </div>
        )}
        <Messages error={error} isReady={Boolean(data)} />
        {data && (
          <>
            {data.reminders.map((reminder) => (
              <div className="notice warn parent-reminder" key={reminder.id}>
                <p>
                  <strong>Reminder:</strong> {reminder.text}
                </p>
                {reminder.can_book && <Link to={`/book?pet=${reminder.pet_id}`}>Book a visit</Link>}
              </div>
            ))}
            <section className="card">
              <h2>Your appointments</h2>
              {shown.map((appointment) => (
                <div className="parent-row" key={appointment.id}>
                  <div>
                    <strong>
                      {longDay(appointment.day)}, {appointment.time}
                    </strong>
                    <p className="muted">
                      {appointment.pet}, {appointment.service} with {appointment.staff}
                    </p>
                  </div>
                  {appointment.can_move ? (
                    <Link className="btn-secondary" to={`/book?pet=${appointment.pet_id}&move=${appointment.id}`}>
                      Move
                    </Link>
                  ) : (
                    <span className="chip ok">At the clinic</span>
                  )}
                </div>
              ))}
              <Pager {...pager} />
              <p className="muted">
                {data.appointments.length ? 'To cancel an appointment, call the clinic.' : 'Nothing booked yet.'}
              </p>
            </section>
            {data.pets.map((pet) => (
              <Pet key={pet.id} pet={pet} />
            ))}
            {!data.pets.length && <p className="muted">No pets are linked to your login yet. Ask the clinic.</p>}
          </>
        )}
      </main>
    </div>
  )
}

export default ParentHome
