import { Link } from 'react-router-dom'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import Pager from '../components/Pager.jsx'
import { shortDay, today } from '../format.js'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import usePages from '../hooks/usePages.js'
import { call } from '../odoo.js'
import './Reminders.css'

function Reminder({ reminder, isBusy, onMark }) {
  const { owner, pet, phone, whatsapp, message } = reminder
  const day = reminder.reminded_on === today() ? 'today' : shortDay(reminder.reminded_on)

  return (
    <li className="reminder">
      <div className="reminder-head">
        <div>
          <Link to={`/pets/${reminder.pet_id}`}>
            <strong>{pet}</strong>
          </Link>
          <span className="muted">
            {owner}, {phone || 'no phone number'}
          </span>
        </div>
        <span className={`chip ${reminder.is_overdue ? 'bad' : 'warn'}`}>
          {reminder.about}
          {reminder.time ? `, ${reminder.time}` : `, ${reminder.is_overdue ? 'was due' : 'due'} ${shortDay(reminder.day)}`}
        </span>
      </div>
      {reminder.reminded_on ? (
        <div className="reminder-actions">
          <span className="chip ok">
            Reminded {day}, {reminder.reminded_time}
          </span>
          <button type="button" className="reminder-undo" disabled={isBusy} onClick={() => onMark(false)}>
            Undo
          </button>
        </div>
      ) : (
        <>
          <p className="reminder-message">{message}</p>
          <div className="reminder-actions">
            {whatsapp && (
              <a
                className="btn"
                href={`https://wa.me/${whatsapp}?text=${encodeURIComponent(message)}`}
                target="_blank"
                rel="noreferrer"
                onClick={() => onMark(true)}
              >
                Send on WhatsApp
              </a>
            )}
            <button type="button" className="btn-secondary" disabled={isBusy} onClick={() => onMark(true)}>
              I called them
            </button>
          </div>
        </>
      )}
    </li>
  )
}

function ReminderList({ rows, empty, isBusy, onMark }) {
  const { shown, pager } = usePages(rows, 5)
  if (!rows.length) return <p className="muted">{empty}</p>
  return (
    <>
      <ul className="reminder-list">
        {shown.map((reminder) => (
          <Reminder
            key={reminder.id}
            reminder={reminder}
            isBusy={isBusy}
            onMark={(isReminded) => onMark(reminder.id, isReminded)}
          />
        ))}
      </ul>
      <Pager {...pager} />
    </>
  )
}

// The front desk reminds parents the day before a visit, and before a vaccine is overdue
function Reminders() {
  const { data: reminders, error, setData } = useLoad(() => call('pashu.reminder', 'reminders'))
  const marking = useAction()
  const left = reminders?.filter((reminder) => !reminder.reminded_on).length

  return (
    <Page
      title="Reminders"
      subtitle={reminders ? `${left} left to send. Parents with a login also see these in their app.` : ''}
    >
      <Messages error={error || marking.error} isReady={Boolean(reminders)} />
      {reminders && (
        <div className="columns">
          {[
            ['appointment', 'Visits tomorrow', 'No visits tomorrow.'],
            ['vaccine', 'Vaccines due this week or overdue', 'No vaccines due this week.'],
          ].map(([kind, title, empty]) => (
            <section className="card" key={kind}>
              <h2>{title}</h2>
              <ReminderList
                rows={reminders.filter((reminder) => reminder.kind === kind)}
                empty={empty}
                isBusy={marking.isBusy}
                onMark={(id, isReminded) =>
                  marking.run(async () => setData(await call('pashu.reminder', 'mark', [kind, id, isReminded])))
                }
              />
            </section>
          ))}
        </div>
      )}
    </Page>
  )
}

export default Reminders
