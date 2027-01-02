import { addDays, plural, shortDay, today } from '../format.js'
import useLoad from '../hooks/useLoad.js'
import { call } from '../odoo.js'
import Messages from './Messages.jsx'

// Choose dates and a free kennel. value: { check_in, nights, kennel_id }
// onChange is a state setter. A free kennel is chosen for you; the user can take another one.
function KennelPicker({ species, value, onChange }) {
  const { check_in: checkIn, nights, kennel_id: kennelId } = value
  const key = `${species} ${checkIn} ${nights}`
  const { data, error, isLoading } = useLoad(async () => {
    const result = await call('pashu.kennel', 'free_kennels', [checkIn, addDays(checkIn, nights), species])
    const free = result.kennels.filter((kennel) => kennel.is_free)
    // The dates may have changed again while Odoo was answering
    onChange((now) =>
      now.check_in === checkIn && now.nights === nights ? { ...now, kennel_id: free[0]?.id || null } : now,
    )
    return { free, total: result.kennels.length }
  }, key)

  const update = (change) => onChange({ ...value, ...change, kennel_id: null })

  return (
    <>
      <div className="board-field-row">
        <label className="field">
          Check in
          <input
            type="date"
            min={today()}
            value={checkIn}
            onChange={(event) => event.target.value && update({ check_in: event.target.value })}
          />
        </label>
        <label className="field">
          Nights
          <select value={nights} onChange={(event) => update({ nights: Number(event.target.value) })}>
            {Array.from({ length: 30 }, (_, index) => (
              <option key={index} value={index + 1}>
                {index + 1}
              </option>
            ))}
          </select>
        </label>
      </div>
      <Messages error={error} isReady={!isLoading} />
      {data && data.free.length === 0 && (
        <div className="notice bad board-notice" role="alert">
          <strong>No {species} kennel is free</strong>
          <span>All {data.total} are booked for these dates. Try different dates.</span>
        </div>
      )}
      {data && data.free.length > 0 && (
        <label className="field">
          Kennel, {shortDay(checkIn)} to {shortDay(addDays(checkIn, nights))} ({plural(data.free.length, 'free kennel')})
          <select
            value={kennelId || ''}
            onChange={(event) => onChange({ ...value, kennel_id: Number(event.target.value) })}
          >
            {data.free.map((kennel) => (
              <option key={kennel.id} value={kennel.id}>
                {kennel.name}
              </option>
            ))}
          </select>
        </label>
      )}
    </>
  )
}

export default KennelPicker
