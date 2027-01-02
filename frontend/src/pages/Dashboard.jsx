import Page from '../components/Page.jsx'
import './Dashboard.css'

const RANGE_OPTIONS = [
  { id: 'today', label: 'Today', active: false },
  { id: '7d', label: 'Last 7 days', active: false },
  { id: '30d', label: 'Last 30 days', active: true },
]

const KPI_CARDS = [
  { label: 'Income before GST', value: '₹1,05,882', sub: 'Boarding earned the most' },
  { label: 'Money received', value: '₹1,29,426', sub: 'Includes GST and advances' },
  { label: 'Still owed to us', value: '₹8,346', sub: 'All unpaid bills' },
  { label: 'Kennels filled', value: '11.3%', sub: 'Of all kennel nights' },
  { label: 'Enquiries that paid', value: '18 of 31', sub: '58% became paying visits' },
]

const SERVICE_INCOME = [
  { service: 'Boarding', amount: '₹40,500', percent: 100, top: true },
  { service: 'Grooming', amount: '₹22,500', percent: 55.6, top: false },
  { service: 'Pharmacy', amount: '₹21,882', percent: 54.0, top: false },
  { service: 'Consultation', amount: '₹13,000', percent: 32.1, top: false },
  { service: 'Wellness Plan', amount: '₹8,000', percent: 19.8, top: false },
]

const ALERTS = [
  {
    tone: 'bad',
    title: 'Low stock:',
    text: 'Tick & Flea Spot-on, 3 pipettes left',
  },
  {
    tone: 'warn',
    title: 'Expires 8 Jan:',
    text: '7-in-1 Vaccine batch SV-01, 4 doses left',
  },
  {
    tone: 'warn',
    title: 'Vaccines:',
    text: '15 pets due in the next 7 days, 2 overdue',
  },
  {
    tone: 'warn',
    title: 'Kennels:',
    text: 'all 8 dog kennels are full from 8 to 11 Jan',
  },
]

const UNPAID_BILLS = [
  { owner: 'Arjun Desai', reason: 'Wellness Plan', due: '₹4,440' },
  { owner: 'Jay Parmar', reason: 'Grooming', due: '₹770' },
  { owner: 'Priya Nair', reason: 'Grooming', due: '₹770' },
  { owner: 'Pooja Trivedi', reason: 'Grooming', due: '₹770' },
  { owner: 'Omar Sheikh', reason: 'Vet visit', due: '₹762.50' },
]

const TOP_PRODUCTS = [
  { product: 'Antibiotic 250mg', sold: 100, income: '₹2,500' },
  { product: 'Deworming Tablet', sold: 20, income: '₹1,176' },
  { product: 'Dog Food 3kg', sold: 12, income: '₹14,400' },
  { product: 'Ear Drops', sold: 10, income: '₹2,156' },
]

// Design: docs/design/6-dashboard.png (UI only)
function Dashboard() {
  return (
    <Page
      title="How the clinic is doing"
      subtitle="3 December to 2 January"
      actions={
        <div className="dash-ranges" role="group" aria-label="Date range">
          {RANGE_OPTIONS.map((option) => (
            <button
              key={option.id}
              type="button"
              className={`btn-secondary dash-range-btn${
                option.active ? ' dash-range-btn--active' : ''
              }`}
              tabIndex={-1}
            >
              {option.label}
            </button>
          ))}
        </div>
      }
    >
      <div className="dash-layout">
        <section className="dash-kpis" aria-label="Key metrics">
          {KPI_CARDS.map((kpi) => (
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
              {SERVICE_INCOME.map((item) => (
                <div key={item.service} className="dash-bar-row">
                  <span className="dash-bar-label">{item.service}</span>
                  <div className="dash-bar-track" aria-hidden="true">
                    <div
                      className={`dash-bar-fill${item.top ? ' dash-bar-fill--top' : ''}`}
                      style={{ width: `${item.percent}%` }}
                    />
                  </div>
                  <span className="dash-bar-amount">{item.amount}</span>
                </div>
              ))}
            </div>
          </section>

          <section className="card dash-card" aria-label="Needs attention">
            <h2>Needs attention</h2>
            <div className="dash-alerts">
              {ALERTS.map((alert) => (
                <div key={alert.title} className={`notice ${alert.tone} dash-alert`}>
                  <strong>{alert.title}</strong> {alert.text}
                </div>
              ))}
            </div>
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
                  {UNPAID_BILLS.map((row) => (
                    <tr key={row.owner}>
                      <th scope="row">{row.owner}</th>
                      <td>{row.reason}</td>
                      <td className="number dash-num-bold">{row.due}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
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
                  {TOP_PRODUCTS.map((item) => (
                    <tr key={item.product}>
                      <th scope="row">{item.product}</th>
                      <td className="number">{item.sold}</td>
                      <td className="number">{item.income}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      </div>
    </Page>
  )
}

export default Dashboard
