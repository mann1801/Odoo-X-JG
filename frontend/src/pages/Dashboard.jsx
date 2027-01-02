import { useState } from 'react'
import { Link } from 'react-router-dom'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import Pager from '../components/Pager.jsx'
import { addDays, longDay, money, today } from '../format.js'
import useLoad from '../hooks/useLoad.js'
import usePages from '../hooks/usePages.js'
import { call } from '../odoo.js'
import './Dashboard.css'

const RANGES = [
  { days: 1, label: 'Today' },
  { days: 7, label: 'Last 7 days' },
  { days: 30, label: 'Last 30 days' },
]

function getKpis(numbers) {
  const best = numbers.income_by_service[0]
  const { total, paying, percent } = numbers.enquiries
  return [
    {
      label: 'Income before GST',
      value: money(Math.round(numbers.income)),
      sub: best?.income ? `${best.name} earned the most` : 'No confirmed bills',
    },
    { label: 'Money received', value: money(Math.round(numbers.received)), sub: 'Includes GST and advances' },
    { label: 'Still owed to us', value: money(Math.round(numbers.owed)), sub: 'All unpaid bills' },
    { label: 'Kennels filled', value: `${numbers.kennels_filled_percent}%`, sub: 'Of all kennel nights' },
    { label: 'Enquiries that paid', value: `${paying} of ${total}`, sub: `${percent}% became paying visits` },
  ]
}

// Design: docs/design/6-dashboard.png
function Dashboard() {
  const [days, setDays] = useState(30)
  const from = addDays(today(), 1 - days)
  const { data: numbers, error, isLoading } = useLoad(
    () => call('pashu.dashboard', 'dashboard', [from, today()]),
    days,
    { keep: true },
  )
  const alerts = useLoad(() => call('pashu.dashboard', 'alerts'))
  const attention = usePages(alerts.data, 6)
  const owing = usePages(numbers?.who_owes, 5)
  const services = numbers?.income_by_service || []
  const highest = Math.max(...services.map((item) => item.income), 1)

  return (
    <Page
      title="How the clinic is doing"
      subtitle={days === 1 ? longDay(today()) : `${longDay(from)} to ${longDay(today())}`}
      actions={
        <div className="dash-ranges" role="group" aria-label="Date range">
          {RANGES.map((range) => (
            <button
              key={range.days}
              type="button"
              className={`btn-secondary dash-range-btn${range.days === days ? ' dash-range-btn--active' : ''}`}
              aria-pressed={range.days === days}
              onClick={() => setDays(range.days)}
            >
              {range.label}
            </button>
          ))}
        </div>
      }
    >
      <Messages error={error || alerts.error} isReady={Boolean(numbers)} />
      {numbers && (
        <div className="dash-layout" aria-busy={isLoading}>
          <section className="dash-kpis" aria-label="Key metrics">
            {getKpis(numbers).map((kpi) => (
              <article key={kpi.label} className="card dash-kpi-card">
                <span className="dash-kpi-label">{kpi.label}</span>
                <strong className="dash-kpi-value">{kpi.value}</strong>
                <span className="dash-kpi-sub">{kpi.sub}</span>
              </article>
            ))}
          </section>

          <div className="dash-row dash-row--mid">
            <section className="card dash-card" aria-label="Income by service, before GST">
              <h2>Income by service, before GST</h2>
              <div className="dash-bars">
                {services.map((item) => (
                  <div key={item.type} className="dash-bar-row">
                    <span className="dash-bar-label">{item.name}</span>
                    <div className="dash-bar-track" aria-hidden="true">
                      <div
                        className={`dash-bar-fill${item.income === highest ? ' dash-bar-fill--top' : ''}`}
                        style={{ width: `${Math.max(0, (item.income / highest) * 100)}%` }}
                      />
                    </div>
                    <span className="dash-bar-amount">{money(item.income)}</span>
                  </div>
                ))}
                {services.length === 0 && <p className="muted">No confirmed bills in these days.</p>}
              </div>
            </section>

            <section className="card dash-card" aria-label="Needs attention">
              <h2>Needs attention</h2>
              <div className="dash-alerts">
                {attention.shown.map((alert) => (
                  <div
                    key={`${alert.kind} ${alert.ids}`}
                    className={`notice ${alert.level === 'urgent' ? 'bad' : 'warn'} dash-alert`}
                  >
                    <strong>{alert.title}:</strong> {alert.message}
                  </div>
                ))}
                {alerts.data?.length === 0 && <p className="muted">Nothing today.</p>}
              </div>
              <Pager {...attention.pager} label="Pages of alerts" />
            </section>
          </div>

          <div className="dash-row">
            <section className="card dash-card" aria-label="Who still owes us">
              <h2>Who still owes us</h2>
              <div className="dash-table-wrap">
                <table className="dash-table">
                  <thead>
                    <tr>
                      <th scope="col">Owner</th>
                      <th scope="col">For</th>
                      <th scope="col" className="number">
                        Due
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {owing.shown.map((row) => (
                      <tr key={row.bill_id}>
                        <th scope="row">
                          <Link to={`/bills/${row.bill_id}`}>{row.owner}</Link>
                        </th>
                        <td>{row.for}</td>
                        <td className="number dash-num-bold">{money(row.due)}</td>
                      </tr>
                    ))}
                    {numbers.who_owes.length === 0 && (
                      <tr>
                        <td colSpan="3">Everyone has paid.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
              <Pager {...owing.pager} label="Pages of unpaid bills" />
            </section>

            <section className="card dash-card" aria-label="Best-selling products">
              <h2>Best-selling products</h2>
              <div className="dash-table-wrap">
                <table className="dash-table">
                  <thead>
                    <tr>
                      <th scope="col">Product</th>
                      <th scope="col" className="number">
                        Sold
                      </th>
                      <th scope="col" className="number">
                        Income
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {numbers.best_sellers.map((item) => (
                      <tr key={item.id}>
                        <th scope="row">{item.name}</th>
                        <td className="number">{item.sold}</td>
                        <td className="number">{money(item.income)}</td>
                      </tr>
                    ))}
                    {numbers.best_sellers.length === 0 && (
                      <tr>
                        <td colSpan="3">Nothing sold in these days.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        </div>
      )}
    </Page>
  )
}

export default Dashboard
