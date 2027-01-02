import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import BillButton from '../components/BillButton.jsx'
import EmergencyPanel from '../components/EmergencyPanel.jsx'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import Pager from '../components/Pager.jsx'
import PetSelect from '../components/PetSelect.jsx'
import SearchField from '../components/SearchField.jsx'
import useSession from '../context/useSession.js'
import { addDays, capital, longDay, shortDay, today } from '../format.js'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import { call } from '../odoo.js'
import './Appointments.css'

const PIXELS_PER_MINUTE = 2.1 // 20 minutes are 42px high

// Brings a booking into view when it opens. Does nothing if it is already visible.
const scrollToOpen = (node) => node?.scrollIntoView({ block: 'nearest', inline: 'nearest' })

// '1:20 PM' as minutes since midnight
function toMinutes(time) {
  const [, hour, minute, half] = time.match(/(\d+):(\d+) (AM|PM)/)
  return (Number(hour) % 12) * 60 + Number(minute) + (half === 'PM' ? 720 : 0)
}

function StaffColumn({ person, opens, closes, picked, openId, canPick, onPick, onOpen }) {
  const place = (from, minutes) => ({
    top: (from - opens) * PIXELS_PER_MINUTE,
    height: minutes * PIXELS_PER_MINUTE - 2,
  })
  const role = person.is_senior ? 'Senior groomer' : capital(person.role)

  return (
    <div className="appt-col">
      <div className="appt-col-head">
        <strong title={person.name}>{person.name.split(' ').slice(0, person.role === 'vet' ? 2 : 1).join(' ')}</strong>
        <span>{role}</span>
      </div>
      <div
        className={`appt-track${person.on_leave ? ' appt-track--away' : ''}`}
        style={{ height: (closes - opens) * PIXELS_PER_MINUTE }}
        title={person.reason || undefined}
      >
        {person.on_leave && <div className="appt-away-label">Away</div>}
        {canPick &&
          person.slots.map((slot) => (
            <button
              key={slot.start}
              type="button"
              className={`appt-slot${picked?.start === slot.start && picked.staff_id === person.id ? ' is-picked' : ''}`}
              style={place(toMinutes(slot.time), 20)}
              aria-label={`${slot.time}, ${person.name}`}
              onClick={() => onPick({ ...slot, staff_id: person.id, staff: person.name })}
            >
              {slot.time.replace(/ .M/, '')}
            </button>
          ))}
        {person.booked.map((booking) => {
          const from = toMinutes(booking.time)
          const kind = booking.kind === 'consultation' ? 'vet' : 'groom'
          const tone = person.on_leave ? 'alert' : booking.is_emergency ? 'emergency' : kind
          return (
            <button
              key={booking.id}
              type="button"
              className={`appt-booking appt-booking--${tone}${booking.id === openId ? ' is-open' : ''}`}
              ref={booking.id === openId ? scrollToOpen : undefined}
              style={place(from, toMinutes(booking.end_time) - from)}
              onClick={() => onOpen(booking.id)}
            >
              <strong>{booking.pet}</strong>
              <span>{booking.state === 'booked' ? booking.room : capital(booking.state)}</span>
            </button>
          )
        })}
      </div>
    </div>
  )
}

// One booking, and what can be done with it
function BookingPanel({ booking, can, onChanged, onMove, onClose }) {
  const action = useAction()
  const isVisit = booking.kind === 'consultation'
  const canChange = can('front_desk', 'vet', 'groomer')
  const isOpen = booking.state === 'booked' || booking.state === 'checked_in'

  const button = (label, method) => (
    <button
      type="button"
      className="btn-secondary"
      disabled={action.isBusy}
      onClick={() =>
        action.run(async () => {
          await call('pashu.appointment', method, [[booking.id]])
          onChanged(method === 'action_cancel' || method === 'action_no_show')
        })
      }
    >
      {label}
    </button>
  )

  return (
    <>
      <h2>{booking.pet}</h2>
      <p className="appt-note">
        {booking.service}, {booking.time} to {booking.end_time}
        <br />
        {booking.room}
        <br />
        {booking.owner}, {booking.phone}
      </p>
      <div>
        <span className={`chip ${booking.state === 'completed' ? 'ok' : 'warn'}`}>{capital(booking.state)}</span>{' '}
        {booking.is_emergency && <span className="chip bad">Emergency</span>}
      </div>
      <Messages error={action.error} />
      <div className="appt-actions">
        {isVisit && can('vet', 'front_desk') && (
          <Link className="btn" to={`/visit/${booking.id}`}>
            Vet visit
          </Link>
        )}
        {canChange && booking.state === 'booked' && button('Check in', 'action_check_in')}
        {canChange && isOpen && !isVisit && button('Mark as done', 'action_complete')}
        {can('front_desk') && booking.state !== 'booked' && (
          <BillButton billId={booking.bill_id} appointment_ids={[booking.id]} />
        )}
        {can('front_desk', 'vet') && booking.state === 'booked' && (
          <button type="button" className="btn-secondary" onClick={onMove}>
            Change the time
          </button>
        )}
        {canChange && booking.state === 'booked' && button('Did not come', 'action_no_show')}
        {canChange && isOpen && button('Cancel booking', 'action_cancel')}
        <button type="button" className="btn-secondary" onClick={onClose}>
          Close
        </button>
      </div>
    </>
  )
}

// Bookings with someone who is on leave
function LeaveConflicts({ conflicts, onMoved, onOpen }) {
  const action = useAction()
  return conflicts.map((conflict) => (
    <div key={conflict.id} className="appt-conflict">
      <h2>Needs someone new</h2>
      <p className="appt-alert-text">
        {conflict.staff} is away. {conflict.pet}&apos;s {conflict.service.toLowerCase()} on {shortDay(conflict.day)} at{' '}
        {conflict.time} has to move.
      </p>
      <Messages error={action.error} />
      <div className="appt-actions">
        {conflict.can_move_to.map((person) => (
          <button
            key={person.id}
            type="button"
            className="btn-secondary"
            disabled={action.isBusy}
            onClick={() =>
              action.run(async () => {
                await call('pashu.appointment', 'write', [[conflict.id], { staff_id: person.id }])
                onMoved()
              })
            }
          >
            Move {conflict.pet} to {person.name}
          </button>
        ))}
        <button type="button" className="btn-secondary" onClick={() => onOpen(conflict)}>
          {conflict.can_move_to.length ? 'Show it' : 'Nobody is free then. Show it'}
        </button>
      </div>
    </div>
  ))
}

// Bookings on any day for a phone number or name. A click opens that day.
function FoundBookings({ search, page, onPage, onOpen }) {
  const { data, error } = useLoad(
    () => call('pashu.appointment', 'find_appointments', [search, page]),
    `${page} ${search}`,
    { keep: true },
  )
  return (
    <>
      <Messages error={error} isReady={Boolean(data)} />
      {data?.total === 0 && <p className="appt-note">No bookings match “{search}”.</p>}
      {data?.rows.map((row) => (
        <button key={row.id} type="button" className="appt-found" onClick={() => onOpen(row)}>
          <strong>
            {shortDay(row.day)}, {row.time}
          </strong>
          <span>
            {row.pet}, {row.service} with {row.staff}
          </span>
          <span>
            {row.owner}, {row.phone || 'no phone number'}
          </span>
          <span>
            {capital(row.state)}
            {row.is_emergency && ', emergency'}
          </span>
        </button>
      ))}
      {data && <Pager {...data} onPage={onPage} />}
    </>
  )
}

// Design: docs/design/2-appointments.png
function Appointments() {
  const { can } = useSession()
  const [params, setParams] = useSearchParams()
  const day = params.get('day') || today()
  const openId = Number(params.get('open')) || null
  const petId = Number(params.get('pet')) || null
  const canBook = can('front_desk', 'vet')
  const isEmergency = can('front_desk') && params.has('emergency')

  const options = useLoad(() => call('pashu.app', 'options'))
  const services = (options.data || []).filter((product) => ['consultation', 'grooming'].includes(product.type))
  const [pickedService, setPickedService] = useState(null)
  const [moving, setMoving] = useState(null) // the booking that gets a new time
  const serviceId = moving?.service_id || pickedService || services.find((s) => s.type === 'consultation')?.id
  const forPet = moving?.pet_id || petId

  const schedule = useLoad(
    () => serviceId && call('pashu.appointment', 'free_slots', [serviceId, day, forPet || false]),
    `${serviceId} ${day} ${forPet}`,
    { keep: true },
  )
  const conflicts = useLoad(() => (canBook ? call('pashu.appointment', 'leave_conflicts') : []))
  const [slot, setSlot] = useState(null)
  const [reason, setReason] = useState('')
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')
  const [foundPage, setFoundPage] = useState(1)
  const booking = useAction()

  const data = schedule.data
  const opened = data?.staff.flatMap((person) => person.booked).find((item) => item.id === openId)

  // Changes the address, so a schedule can be reloaded or opened from another screen
  function show(change) {
    const next = { day, open: openId, pet: petId, ...change }
    setParams(Object.fromEntries(Object.entries(next).filter(([, value]) => value)), { replace: true })
    setSlot(null)
    setNotice('')
    booking.setError('')
  }

  // The emergency is checked in. If another booking made room, the front desk tells its owner.
  function finishEmergency({ id, pet, time, staff, room, moved }) {
    show({ day: today(), open: id, pet: null })
    setNotice(
      <>
        <strong>{pet}</strong> is checked in for {time} with {staff}, {room}.
        {moved && (
          <span className="appt-moved">
            {moved.pet} moved to {moved.time} with {moved.staff}. Tell {moved.owner}, {moved.phone || 'no phone number'}.
            {moved.whatsapp && (
              <a
                href={`https://wa.me/${moved.whatsapp}?text=${encodeURIComponent(moved.message)}`}
                target="_blank"
                rel="noreferrer"
              >
                Send on WhatsApp
              </a>
            )}
          </span>
        )}
      </>,
    )
    refresh()
  }

  function refresh() {
    schedule.reload()
    conflicts.reload()
  }

  const book = () =>
    booking.run(async () => {
      const time = { start: slot.start, staff_id: slot.staff_id, room_id: slot.room_id }
      let id = moving?.id
      if (moving) await call('pashu.appointment', 'write', [[id], time])
      else {
        const values = { ...time, pet_id: petId, service_id: serviceId, reason: reason.trim() || false }
        id = (await call('pashu.appointment', 'create', [[values]]))[0]
      }
      const message = `${moving ? 'Moved to' : 'Booked for'} ${slot.time} with ${slot.staff}.`
      setMoving(null)
      setReason('')
      show({ open: id, pet: null })
      setNotice(message)
      refresh()
    })

  // Why some people have no free times for this pet, such as "Only a senior groomer can take Rocky"
  const reasons = forPet
    ? [...new Set(data?.staff.filter((person) => person.role === data.staff.find((p) => !p.reason)?.role).map((p) => p.reason))]
    : []

  // Starts at the opened booking, the first free time, or now for an emergency
  function scrollToStart(node) {
    if (!node || node.dataset.day === day) return
    node.dataset.day = day
    const start = node.querySelector('.is-open') || node.querySelector('.appt-slot')
    if (start) node.scrollTop = start.offsetTop - 40
    else if (isEmergency) {
      const now = new Date().toLocaleTimeString('en-GB', { timeZone: 'Asia/Kolkata' })
      const [hour, minute] = now.split(':').map(Number)
      node.scrollTop = (hour * 60 + minute - 30 - opens) * PIXELS_PER_MINUTE
    }
  }

  const opens = data ? toMinutes(data.opens) : 0
  const closes = data ? toMinutes(data.closes) : 0
  const hours = []
  for (let minutes = opens; minutes < closes; minutes += 60) hours.push(minutes)

  return (
    <Page
      title="Appointments"
      subtitle={`${longDay(day)}${data ? `, open ${data.opens} to ${data.closes}` : ''}`}
      actions={
        <>
          {can('front_desk') && (
            <button
              type="button"
              className="btn emergency-btn"
              onClick={() => {
                setMoving(null)
                setSearch('')
                show({ day: today(), open: null, pet: null, emergency: 1 })
              }}
            >
              Emergency walk-in
            </button>
          )}
          <button type="button" className="btn-secondary" onClick={() => show({ day: addDays(day, -1), open: null })}>
            Day before
          </button>
          <input
            type="date"
            className="appt-day"
            aria-label="Day"
            value={day}
            onChange={(event) => event.target.value && show({ day: event.target.value, open: null })}
          />
          <button type="button" className="btn-secondary" onClick={() => show({ day: addDays(day, 1), open: null })}>
            Next day
          </button>
        </>
      }
    >
      <Messages error={options.error || schedule.error} isReady={Boolean(data)} />
      {data && (
        <div className="appt-layout">
          <section className="card appt-schedule-card" aria-label="Schedule" aria-busy={schedule.isLoading}>
            <div className="appt-grid-scroll" ref={scrollToStart}>
              <div
                className="appt-grid"
                style={{ gridTemplateColumns: `42px repeat(${data.staff.length}, minmax(84px, 1fr))` }}
              >
                <div className="appt-time-axis" aria-hidden="true">
                  {hours.map((minutes) => (
                    <span
                      key={minutes}
                      className="appt-time-label"
                      style={{ top: (minutes - opens) * PIXELS_PER_MINUTE }}
                    >
                      {((minutes / 60 + 11) % 12) + 1}:00
                    </span>
                  ))}
                </div>
                {data.staff.map((person) => (
                  <StaffColumn
                    key={person.id}
                    person={person}
                    opens={opens}
                    closes={closes}
                    picked={slot}
                    openId={openId}
                    canPick={canBook && !isEmergency && !schedule.isLoading}
                    onOpen={(id) => {
                      setMoving(null)
                      show({ open: id })
                    }}
                    onPick={(picked) => {
                      if (openId && !moving) show({ open: null })
                      setNotice('')
                      setSlot(picked)
                    }}
                  />
                ))}
              </div>
            </div>
          </section>

          <aside className="card appt-side-card" aria-label="Booking">
            {!isEmergency && (
              <SearchField
                label="Find a booking by phone number or name"
                value={search}
                onChange={(text) => {
                  setSearch(text)
                  setFoundPage(1)
                }}
              />
            )}
            {search.trim() ? (
              <FoundBookings
                search={search.trim()}
                page={foundPage}
                onPage={setFoundPage}
                onOpen={(row) => {
                  setSearch('')
                  setMoving(null)
                  show({ day: row.day, open: row.id, pet: null })
                }}
              />
            ) : (
              <>
                {notice && (
                  <div className="notice ok" role="status">
                    {notice}
                  </div>
                )}
                {isEmergency && <EmergencyPanel onDone={finishEmergency} onClose={() => show({})} />}
                {opened && !moving && !isEmergency && (
                  <BookingPanel
                    key={opened.id}
                    booking={opened}
                    can={can}
                    onMove={() => {
                      setMoving(opened)
                      setSlot(null)
                      setNotice('')
                    }}
                    onClose={() => show({ open: null })}
                    onChanged={(isGone) => {
                      if (isGone) show({ open: null })
                      refresh()
                    }}
                  />
                )}
                {canBook && !isEmergency && (!opened || moving) && (
                  <>
                    <h2>{moving ? `Change ${moving.pet}'s time` : 'Book a visit'}</h2>
                    {!moving && (
                      <>
                        <PetSelect value={petId} onChange={(pet) => show({ pet: pet?.id, open: null })} />
                        <label className="field">
                          Service
                          <select
                            value={serviceId || ''}
                            onChange={(event) => {
                              setPickedService(Number(event.target.value))
                              setSlot(null)
                            }}
                          >
                            {services.map((service) => (
                              <option key={service.id} value={service.id}>
                                {service.name}, {service.minutes} min
                              </option>
                            ))}
                          </select>
                        </label>
                      </>
                    )}
                    {!slot && (
                      <p className="appt-note">Pick a free time in the schedule. The room is chosen for you.</p>
                    )}
                    {reasons.filter(Boolean).map((text) => (
                      <p key={text} className="appt-note">
                        {text}.
                      </p>
                    ))}
                    {slot && (
                      <div className="notice ok">
                        <strong>{slot.time}</strong> with {slot.staff}
                        <br />
                        {shortDay(day)}, {slot.room}
                      </div>
                    )}
                    {slot && !moving && (
                      <label className="field">
                        Reason
                        <input type="text" value={reason} onChange={(event) => setReason(event.target.value)} />
                      </label>
                    )}
                    <Messages error={booking.error} />
                    {slot && (
                      <button
                        type="button"
                        className="btn"
                        disabled={booking.isBusy || (!moving && !petId)}
                        onClick={book}
                      >
                        {moving ? 'Move it here' : petId ? 'Book it' : 'Choose a pet first'}
                      </button>
                    )}
                    {moving && (
                      <button type="button" className="btn-secondary" onClick={() => setMoving(null)}>
                        Keep the old time
                      </button>
                    )}
              </>
            )}
            {!canBook && !opened && <p className="appt-note">Choose a booking to see it.</p>}
            <LeaveConflicts
              conflicts={conflicts.data || []}
              onMoved={refresh}
              onOpen={(conflict) => show({ day: conflict.day, open: conflict.id })}
            />
              </>
            )}
          </aside>
        </div>
      )}
    </Page>
  )
}

export default Appointments
