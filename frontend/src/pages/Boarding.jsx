import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import BillButton from '../components/BillButton.jsx'
import KennelPicker from '../components/KennelPicker.jsx'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import PetSelect from '../components/PetSelect.jsx'
import useSession from '../context/useSession.js'
import { addDays, capital, plural, shortDay, today, weekDay } from '../format.js'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import { call, list } from '../odoo.js'
import './Boarding.css'

const DAYS_SHOWN = 8

function Board({ kennels, days, openId, onOpen }) {
  const columns = { gridTemplateColumns: `60px repeat(${days.length}, minmax(0, 1fr))` }
  return (
    <div className="board-grid-wrap">
      <div className="board-grid-head" style={columns}>
        <span>Kennel</span>
        {days.map((day) => (
          <span key={day}>{weekDay(day).split(' ').slice(0, 2).join(' ').replace(',', '')}</span>
        ))}
      </div>
      <div className="board-rows" style={{ gridTemplateRows: `repeat(${kennels.length}, minmax(0, 1fr))` }}>
        {kennels.map((kennel) => (
          <div key={kennel.id} className="board-row" style={columns}>
            <span className="board-kennel-label">{kennel.name}</span>
            {days.map((day) => {
              // The kennel is free again on the check-out day
              const stay = kennel.stays.find((item) => item.check_in <= day && day < item.check_out)
              if (!stay) return <div key={day} className="board-cell" />
              const tone = stay.id === openId ? 'new' : kennel.species
              return (
                <button
                  key={day}
                  type="button"
                  className={`board-cell board-cell--${tone}`}
                  title={`${stay.pet}, ${shortDay(stay.check_in)} to ${shortDay(stay.check_out)}`}
                  onClick={() => onOpen(stay.id)}
                >
                  {stay.pet}
                </button>
              )
            })}
          </div>
        ))}
      </div>
    </div>
  )
}

function BookStay({ petId, onPet, onBooked }) {
  const { data: pet } = useLoad(
    () => (petId ? list('pashu.pet', ['name', 'species', 'allergies'], [['id', '=', petId]]).then((rows) => rows[0]) : null),
    petId,
  )
  const [stay, setStay] = useState({ check_in: today(), nights: 1, kennel_id: null })
  const [diet, setDiet] = useState('')
  const [medication, setMedication] = useState('')
  const booking = useAction()

  function book(event) {
    event.preventDefault()
    booking.run(async () => {
      const [id] = await call('pashu.boarding', 'create', [
        [
          {
            pet_id: pet.id,
            kennel_id: stay.kennel_id,
            check_in: stay.check_in,
            check_out: addDays(stay.check_in, stay.nights),
            diet: diet.trim() || false,
            medication: medication.trim() || false,
          },
        ],
      ])
      onBooked(id, stay.check_in)
    })
  }

  return (
    <form className="card board-book-card" onSubmit={book}>
      <h2>Book a stay</h2>
      <PetSelect value={petId} onChange={(chosen) => onPet(chosen?.id)} />
      {pet && (
        <>
          <KennelPicker species={pet.species} value={stay} onChange={setStay} />
          {pet.allergies && <p className="board-field-error">Allergies: {pet.allergies}</p>}
          <div className="board-field-row">
            <label className="field">
              Food
              <input type="text" value={diet} onChange={(event) => setDiet(event.target.value)} />
            </label>
            <label className="field">
              Medicine to give
              <input type="text" value={medication} onChange={(event) => setMedication(event.target.value)} />
            </label>
          </div>
          <Messages error={booking.error} />
          <button type="submit" className="btn board-submit-btn" disabled={booking.isBusy || !stay.kennel_id}>
            Book stay
          </button>
        </>
      )}
    </form>
  )
}

// One stay: its status, its bill and the care checklist
function StayCard({ stayId, onChanged, onClose }) {
  const { can } = useSession()
  const { data: stay, error, reload } = useLoad(() => call('pashu.boarding', 'get_stay', [[stayId]]), stayId)
  const [pickedDay, setPickedDay] = useState(null)
  const action = useAction()

  if (!stay) {
    return (
      <section className="card board-care-card">
        <Messages error={error} isReady={false} />
      </section>
    )
  }

  const days = [...new Set(stay.tasks.map((task) => task.day))]
  const day = pickedDay || days.find((item) => item >= today()) || days.at(-1)
  const canChange = can('front_desk', 'caretaker')

  const button = (label, method, className = 'btn-secondary') => (
    <button
      type="button"
      className={className}
      disabled={action.isBusy}
      onClick={() =>
        action.run(async () => {
          await call('pashu.boarding', method, [[stay.id]])
          if (method === 'action_cancel') onClose()
          else reload()
          onChanged()
        })
      }
    >
      {label}
    </button>
  )

  return (
    <section className="card board-care-card" aria-label={`${stay.pet}'s stay`}>
      <div className="board-care-head">
        <h2>{stay.pet}&apos;s stay</h2>
        <p className="muted">
          Kennel {stay.kennel}, {shortDay(stay.check_in)} to {shortDay(stay.check_out)} ({plural(stay.nights, 'night')}).
          <br />
          {stay.owner}, {stay.phone}
          <br />
          {[stay.diet, stay.medication && `Medicine: ${stay.medication}`, stay.allergies && `Allergies: ${stay.allergies}`]
            .filter(Boolean)
            .join('. ')}
        </p>
      </div>
      <div>
        <span className={`chip ${stay.state === 'checked_in' ? 'ok' : 'warn'}`}>{capital(stay.state)}</span>{' '}
        <span className="muted">{stay.progress}% of care done</span>
      </div>
      <Messages error={action.error} />
      <div className="board-actions">
        {canChange && stay.state === 'booked' && button('Check in', 'action_check_in', 'btn')}
        {canChange && stay.state === 'checked_in' && button('Check out', 'action_check_out', 'btn')}
        {can('front_desk') && stay.state !== 'cancelled' && (
          <BillButton billId={stay.bill_id} boarding_ids={[stay.id]} />
        )}
        {canChange && stay.state === 'booked' && button('Cancel stay', 'action_cancel')}
        <button type="button" className="btn-secondary" onClick={onClose}>
          Close
        </button>
      </div>

      {days.length > 0 && (
        <label className="field">
          Care on
          <select value={day} onChange={(event) => setPickedDay(event.target.value)}>
            {days.map((item) => (
              <option key={item} value={item}>
                {item === today() ? 'Today, ' : ''}
                {weekDay(item)}
              </option>
            ))}
          </select>
        </label>
      )}
      <div className="board-care-list">
        {stay.tasks
          .filter((task) => task.day === day)
          .map((task) => (
            <label key={task.id} className="board-care-item">
              <span className="board-care-label">
                <input
                  type="checkbox"
                  checked={task.is_done}
                  disabled={!can('caretaker') || action.isBusy}
                  onChange={() =>
                    action.run(async () => {
                      await call('pashu.care.task', 'mark_done', [[task.id], !task.is_done])
                      reload()
                    })
                  }
                />
                <span className={task.is_done ? 'board-care-done' : ''} title={task.done_by || undefined}>
                  {task.name}
                </span>
                {task.is_late && <span className="chip bad">Late</span>}
              </span>
              <span className="board-care-time">{task.time}</span>
            </label>
          ))}
      </div>
    </section>
  )
}

// Design: docs/design/4-boarding.png
function Boarding() {
  const { can } = useSession()
  const [params, setParams] = useSearchParams()
  const from = params.get('day') || today()
  const openId = Number(params.get('open')) || null
  const petId = Number(params.get('pet')) || null
  const days = Array.from({ length: DAYS_SHOWN }, (_, index) => addDays(from, index))

  const { data, error, reload } = useLoad(
    () => call('pashu.kennel', 'free_kennels', [from, addDays(from, DAYS_SHOWN)]),
    from,
    { keep: true },
  )
  const kennels = data?.kennels || []
  const count = (species) => plural(kennels.filter((kennel) => kennel.species === species).length, `${species} kennel`)

  function show(change) {
    const next = { day: from, open: openId, pet: petId, ...change }
    setParams(Object.fromEntries(Object.entries(next).filter(([, value]) => value)), { replace: true })
  }

  return (
    <Page
      title="Boarding"
      subtitle={data ? `${count('dog')} and ${count('cat')}` : ''}
      actions={
        <>
          <button type="button" className="btn-secondary" onClick={() => show({ day: addDays(from, -7) })}>
            Week before
          </button>
          <input
            type="date"
            className="board-day"
            aria-label="First day"
            value={from}
            onChange={(event) => event.target.value && show({ day: event.target.value })}
          />
          <button type="button" className="btn-secondary" onClick={() => show({ day: addDays(from, 7) })}>
            Next week
          </button>
        </>
      }
    >
      <Messages error={error} isReady={Boolean(data)} />
      {data && (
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
                Opened
              </span>
            </div>
            <Board kennels={kennels} days={days} openId={openId} onOpen={(id) => show({ open: id, pet: null })} />
          </section>

          <div className="board-side">
            {openId ? (
              <StayCard key={openId} stayId={openId} onChanged={reload} onClose={() => show({ open: null })} />
            ) : (
              <p className="muted">Choose a stay on the board to see its care list.</p>
            )}
            {can('front_desk') && !openId && (
              <BookStay
                petId={petId}
                onPet={(id) => show({ pet: id })}
                onBooked={(id, checkIn) => {
                  const isShown = days.includes(checkIn)
                  show({ open: id, pet: null, day: isShown ? from : checkIn })
                  reload()
                }}
              />
            )}
          </div>
        </div>
      )}
    </Page>
  )
}

export default Boarding
