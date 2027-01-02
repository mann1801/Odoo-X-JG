import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import Messages from '../components/Messages.jsx'
import SlotPicker from '../components/SlotPicker.jsx'
import { longDay } from '../format.js'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import { call } from '../odoo.js'
import './Parent.css'

function BookForm({ home, petId, moved }) {
  const navigate = useNavigate()
  const [serviceId, setServiceId] = useState(moved?.service_id || home.services[0].id)
  const [picked, setPicked] = useState(null)
  const [reason, setReason] = useState('')
  const [turn, setTurn] = useState(0) // loads the free times again after one was taken
  const { run, isBusy, error } = useAction()

  function save() {
    run(async () => {
      try {
        const saved = moved
          ? await call('pashu.parent', 'move', [moved.id, picked.start, picked.staff_id])
          : await call('pashu.parent', 'book', [petId, serviceId, picked.start, picked.staff_id], { reason })
        const verb = moved ? 'Moved' : 'Booked'
        navigate('/', { state: { saved: `${verb}: ${saved.pet}, ${longDay(saved.day)}, ${saved.time}, with ${saved.staff}.` } })
      } catch (problem) {
        setPicked(null)
        setTurn((number) => number + 1)
        throw problem
      }
    })
  }

  return (
    <>
      <section className="card">
        {moved ? (
          <p>
            Now: {moved.service}, {longDay(moved.day)}, {moved.time}, with {moved.staff}. It stays booked until you
            choose a new time.
          </p>
        ) : (
          <>
            <label className="field">
              Service
              <select
                value={serviceId}
                onChange={(event) => {
                  setServiceId(Number(event.target.value))
                  setPicked(null)
                }}
              >
                {home.services.map((service) => (
                  <option key={service.id} value={service.id}>
                    {service.name}, {service.minutes} min
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              What is it about? (optional)
              <input
                type="text"
                maxLength="200"
                value={reason}
                onChange={(event) => setReason(event.target.value)}
              />
            </label>
          </>
        )}
      </section>
      <section className="card">
        <h2>Choose a free time</h2>
        <SlotPicker
          firstDay={moved?.day}
          loadKey={`${petId} ${serviceId} ${turn}`}
          load={(day) => call('pashu.parent', 'free_times', [petId, serviceId, day])}
          picked={picked}
          onPick={setPicked}
        />
      </section>
      <div className="parent-confirm">
        <Messages error={error} />
        <p>{picked ? picked.label : 'Choose a time above.'}</p>
        <button type="button" className="btn" disabled={!picked || isBusy} onClick={save}>
          {moved ? 'Move appointment' : 'Book appointment'}
        </button>
      </div>
    </>
  )
}

// A pet parent books a visit, or moves one: /book?pet=1 or /book?pet=1&move=7
function ParentBook() {
  const [search] = useSearchParams()
  const petId = Number(search.get('pet'))
  const moveId = Number(search.get('move'))
  const { data: home, error } = useLoad(() => call('pashu.parent', 'home'))
  const pet = home?.pets.find(({ id }) => id === petId)
  const moved = home?.appointments.find(({ id }) => id === moveId)
  const isPossible = pet && home.services.length > 0 && (!moveId || moved?.can_move)

  return (
    <div className="parent">
      <header className="parent-head">
        <div>
          <p>PashuMitra Pet Care</p>
          <h1>
            {moveId ? 'Move the visit' : 'Book a visit'}
            {pet ? ` for ${pet.name}` : ''}
          </h1>
        </div>
        <Link to="/">Back</Link>
      </header>
      <main className="parent-body">
        <Messages error={error} isReady={Boolean(home)} />
        {home && !isPossible && <div className="notice bad">This can't be booked or moved here. Please call the clinic.</div>}
        {isPossible && <BookForm home={home} petId={petId} moved={moved} />}
      </main>
    </div>
  )
}

export default ParentBook
