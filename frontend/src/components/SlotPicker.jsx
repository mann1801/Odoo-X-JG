import { useState } from 'react'
import { longDay, today } from '../format.js'
import useLoad from '../hooks/useLoad.js'
import { call } from '../odoo.js'
import Messages from './Messages.jsx'

// Choose a free time for an enquiry. onPick gets { start, staff_id, room_id, label } or null.
function SlotPicker({ serviceId, petId, temperament, picked, onPick }) {
  const [day, setDay] = useState(today())
  const { data, error, isLoading } = useLoad(
    () => call('pashu.appointment', 'free_slots', [serviceId, day, petId || false, temperament || false]),
    `${serviceId} ${day} ${petId} ${temperament}`,
  )
  const staff = (data?.staff || []).filter((person) => person.slots.length)

  return (
    <div className="booking-picker">
      <label className="field booking-picker-day">
        Day
        <input
          type="date"
          min={today()}
          value={day}
          onChange={(event) => {
            if (!event.target.value) return
            setDay(event.target.value)
            onPick(null)
          }}
        />
      </label>
      <Messages error={error} isReady={!isLoading} />
      {data && !staff.length && <p className="muted">No free time on {longDay(day)}. Try another day.</p>}
      {staff.map((person) => (
        <div key={person.id}>
          <strong>{person.name}</strong>
          <div className="booking-slots">
            {person.slots.map((slot) => {
              const isPicked = picked?.start === slot.start && picked.staff_id === person.id
              return (
                <button
                  type="button"
                  key={slot.start}
                  className={`booking-slot${isPicked ? ' is-picked' : ''}`}
                  aria-pressed={isPicked}
                  onClick={() =>
                    onPick({
                      start: slot.start,
                      staff_id: person.id,
                      room_id: slot.room_id,
                      label: `${longDay(day)}, ${slot.time}, ${person.name}, ${slot.room}`,
                    })
                  }
                >
                  {slot.time}
                </button>
              )
            })}
          </div>
        </div>
      ))}
    </div>
  )
}

export default SlotPicker
