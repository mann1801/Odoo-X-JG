import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { call } from '../odoo.js'
import './StockNotices.css'

const EVERY = 30000
const seen = new Set() // closed notifications stay closed until the page is opened again
const keyOf = (notice) => `${notice.status} ${notice.product_id}`

// Shows the manager a notification on any screen when a product is low or high in stock
function StockNotices() {
  const [notices, setNotices] = useState([])
  const [, setClosed] = useState(0)

  useEffect(() => {
    let isOld = false
    const load = () =>
      call('pashu.stock', 'notices').then(
        (rows) => {
          if (isOld) return
          const current = new Set(rows.map(keyOf))
          for (const key of seen) if (!current.has(key)) seen.delete(key) // solved: tell them if it happens again
          setNotices(rows)
        },
        () => {}, // the next try may work, and the screen itself shows its own errors
      )
    load()
    const timer = setInterval(load, EVERY)
    window.addEventListener('stock-changed', load)
    return () => {
      isOld = true
      clearInterval(timer)
      window.removeEventListener('stock-changed', load)
    }
  }, [])

  const fresh = notices.filter((notice) => !seen.has(keyOf(notice)))
  if (!fresh.length) return null

  return (
    <div className="stock-notices" role="status">
      <div className="stock-notices-head">
        <strong>Stock notifications ({fresh.length})</strong>
        <button
          type="button"
          onClick={() => {
            fresh.forEach((notice) => seen.add(keyOf(notice)))
            setClosed((count) => count + 1)
          }}
        >
          Close
        </button>
      </div>
      {fresh.slice(0, 2).map((notice) => (
        <p key={keyOf(notice)}>
          <span className={`chip ${notice.status === 'low' ? 'bad' : 'warn'}`}>
            {notice.status === 'low' ? 'Low' : 'High'}
          </span>{' '}
          {notice.message}
        </p>
      ))}
      <Link to="/stock">{fresh.length > 2 ? `See all ${fresh.length}` : 'Open stock'}</Link>
    </div>
  )
}

export default StockNotices
