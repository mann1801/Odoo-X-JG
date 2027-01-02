import { Link, useParams } from 'react-router-dom'
import Messages from '../components/Messages.jsx'
import useSession from '../context/useSession.js'
import { capital, longDay, shortDay } from '../format.js'
import useLoad from '../hooks/useLoad.js'
import { call } from '../odoo.js'
import './HealthCard.css'

const STATUS = {
  ok: ['ok', 'Done'],
  done: ['ok', 'Done'],
  due_soon: ['warn', 'Due soon'],
  overdue: ['bad', 'Overdue'],
}

// Design: docs/design/health-card.png
// Made for a phone, so it has no side menu. Staff can print it, and pet parents open it themselves.
function HealthCard() {
  const petId = Number(useParams().petId)
  const isParent = useSession().can('pet_parent')
  const { data: card, error } = useLoad(() => call('pashu.pet', 'health_card', [[petId]]), petId)
  if (!card) {
    return (
      <main className="phone">
        <Messages error={error} isReady={false} />
      </main>
    )
  }
  const visit = card.visits[0]

  return (
    <div className="health">
      <header className="health-head">
        <p>PashuMitra health card</p>
        <div className="health-pet">
          {card.photo_url ? (
            <img className="health-photo" src={card.photo_url} alt={card.name} />
          ) : (
            <span className="health-photo" aria-hidden="true">
              {card.name[0]}
            </span>
          )}
          <div>
            <h1>{card.name}</h1>
            <p>
              {[[card.breed, card.species].filter(Boolean).join(' '), card.age, card.weight_kg && `${card.weight_kg} kg`]
                .filter(Boolean)
                .map((text, index) => (index ? text : capital(text)))
                .join(', ')}
            </p>
          </div>
        </div>
      </header>

      <main className="health-body">
        {card.next_vaccine && (
          <section className="health-next">
            <strong>Next vaccine{card.next_vaccine.status === 'overdue' ? ' is overdue' : ''}</strong>
            <h2>{longDay(card.next_vaccine.due_on)}</h2>
            <p>
              {card.next_vaccine.vaccine}, {card.next_vaccine.dose.toLowerCase()}
            </p>
          </section>
        )}
        {card.next_appointment && (
          <section className="card">
            <h2>Next appointment</h2>
            <p>
              {longDay(card.next_appointment.day)}, {card.next_appointment.time}. {card.next_appointment.service} with{' '}
              {card.next_appointment.staff}.
            </p>
          </section>
        )}

        <section className="card">
          <h2>Vaccines</h2>
          {card.vaccines.map((vaccine) => (
            <div className="health-row" key={vaccine.id}>
              <div>
                <strong>
                  {vaccine.vaccine}, {vaccine.dose.toLowerCase()}
                </strong>
                <p className="muted">Given {longDay(vaccine.given_on)}</p>
              </div>
              <span className={`chip ${STATUS[vaccine.status][0]}`}>{STATUS[vaccine.status][1]}</span>
            </div>
          ))}
          {card.vaccines_not_given.map((name) => (
            <div className="health-row" key={name}>
              <div>
                <strong>{name}</strong>
                <p className="muted">Ask the vet about timing</p>
              </div>
              <span className="muted">Not given</span>
            </div>
          ))}
        </section>

        {visit && (
          <section className="card">
            <h2>Last visit</h2>
            <p>
              <strong>
                {shortDay(visit.day)}, {visit.vet}.
              </strong>{' '}
              {visit.diagnosis}
            </p>
            {visit.medicines.map((medicine) => (
              <p key={medicine.name}>
                <strong>{medicine.name}:</strong> {medicine.dosage}
              </p>
            ))}
          </section>
        )}

        <section className="card">
          <h2>Good to know</h2>
          <p>
            {card.allergies ? `Allergies: ${card.allergies}.` : 'No known allergies.'} {capital(card.temperament)}{' '}
            temperament.
          </p>
          {card.wellness_plan_until && <p>Wellness Plan until {longDay(card.wellness_plan_until)}.</p>}
        </section>

        {card.documents.length > 0 && (
          <section className="card">
            <h2>Certificates</h2>
            {card.documents.map((file) => (
              <a key={file.id} href={file.url}>
                {file.name}
              </a>
            ))}
          </section>
        )}
        <div className="actions health-actions">
          <button type="button" className="btn-secondary" onClick={() => window.print()}>
            Print or save as PDF
          </button>
          <Link className="btn-secondary" to={isParent ? '/' : `/pets/${card.id}`}>
            {isParent ? 'Back' : 'Back to the pet'}
          </Link>
        </div>
      </main>
    </div>
  )
}

export default HealthCard
