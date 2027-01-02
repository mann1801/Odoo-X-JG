import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { BILL_STATES } from '../bill.js'
import BillButton from '../components/BillButton.jsx'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import Pager from '../components/Pager.jsx'
import PetSelect from '../components/PetSelect.jsx'
import { money, shortDay } from '../format.js'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import usePages from '../hooks/usePages.js'
import { call } from '../odoo.js'
import './Bill.css'

// Something sold without a visit, such as food
function ShopSale({ options }) {
  const navigate = useNavigate()
  const [pet, setPet] = useState(null)
  const [productId, setProductId] = useState('')
  const sale = useAction()

  function start(event) {
    event.preventDefault()
    sale.run(async () => {
      const bill = await call('sale.order', 'create_bill', [], {
        owner_id: pet.owner_id[0],
        items: [{ product_id: Number(productId), quantity: 1, pet_id: pet.id }],
      })
      navigate(`/bills/${bill.id}`)
    })
  }

  return (
    <form className="card" onSubmit={start}>
      <h2>Sell without a visit</h2>
      <PetSelect value={pet?.id} onChange={setPet} />
      <label className="field">
        Item
        <select value={productId} onChange={(event) => setProductId(event.target.value)}>
          <option value="">Choose an item</option>
          {options
            .filter((product) => product.left !== false || ['wellness_plan', 'puppy_pack'].includes(product.type))
            .map((product) => (
              <option key={product.id} value={product.id} disabled={product.left !== false && product.left < 1}>
                {product.name}, {money(product.price)}
              </option>
            ))}
        </select>
      </label>
      <Messages error={sale.error} />
      <button type="submit" className="btn-secondary" disabled={sale.isBusy || !pet || !productId}>
        Make bill
      </button>
    </form>
  )
}

function Bills() {
  const [page, setPage] = useState(1)
  const { data, error } = useLoad(() => call('sale.order', 'get_bills', [page]), page, { keep: true })
  const options = useLoad(() => call('pashu.app', 'options'))
  const { to_bill: toBill, bills } = data || {}
  const waiting = usePages(toBill, 5)

  return (
    <Page title="Bills" subtitle="Make a bill after a visit or for a stay, then take the payment">
      <Messages error={error || options.error} isReady={Boolean(data)} />
      {data && (
        <div className="columns">
          <div className="bills-side">
            <section className="card">
              <h2>Needs a bill</h2>
              {toBill.length === 0 && <p className="muted">Nothing is waiting.</p>}
              {waiting.shown.map((row) => (
                <div key={`${row.appointment_ids} ${row.boarding_ids}`}>
                  <p>
                    <strong>{row.pets}</strong>, {row.owner}
                  </p>
                  <p className="muted">
                    {row.for}, {shortDay(row.day)}
                  </p>
                  <BillButton appointment_ids={row.appointment_ids} boarding_ids={row.boarding_ids} />
                </div>
              ))}
              <Pager {...waiting.pager} label="Pages of visits without a bill" />
            </section>
            <ShopSale options={options.data || []} />
          </div>
          <section className="card wide">
            <h2>Latest bills</h2>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Bill</th>
                    <th scope="col">Owner</th>
                    <th scope="col">Pets</th>
                    <th scope="col">Status</th>
                    <th scope="col" className="number">
                      Total
                    </th>
                    <th scope="col" className="number">
                      Due
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {bills.map((bill) => (
                    <tr key={bill.id}>
                      <td>
                        <Link to={`/bills/${bill.id}`}>{bill.number}</Link>
                        <div className="muted">{shortDay(bill.day)}</div>
                      </td>
                      <td>{bill.owner}</td>
                      <td>{bill.pets}</td>
                      <td>
                        <span className={`chip ${BILL_STATES[bill.state].chip}`}>{BILL_STATES[bill.state].label}</span>
                      </td>
                      <td className="number">{money(bill.total)}</td>
                      <td className="number">{bill.due ? <strong>{money(bill.due)}</strong> : ''}</td>
                    </tr>
                  ))}
                  {bills.length === 0 && (
                    <tr>
                      <td colSpan="6">No bills yet.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
            <Pager {...data} onPage={setPage} />
          </section>
        </div>
      )}
    </Page>
  )
}

export default Bills
