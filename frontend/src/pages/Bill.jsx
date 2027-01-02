import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { BILL_STATES } from '../bill.js'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import { money, shortDay } from '../format.js'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import { call } from '../odoo.js'
import './Bill.css'

const METHODS = { upi: 'UPI', cash: 'Cash', card: 'Card' }

function Section({ section, canRemove, isBusy, onRemove }) {
  return (
    <div className="bill-section">
      <h2 className="bill-card-title">{section.title}</h2>
      <table className="bill-table">
        <thead>
          <tr>
            <th scope="col">Item</th>
            <th scope="col">Qty</th>
            <th scope="col">Price</th>
            <th scope="col">GST</th>
            <th scope="col">Amount</th>
          </tr>
        </thead>
        <tbody>
          {section.items.map((item) => (
            <tr key={item.id}>
              <th scope="row" className="bill-item-name">
                {item.name}
                <span className="bill-stock-batch">
                  {item.pet && ` ${item.pet}`}
                  {item.discount_percent > 0 && `, ${item.discount_percent}% off`}
                </span>
                {canRemove && (
                  <button
                    type="button"
                    className="bill-remove"
                    disabled={isBusy}
                    aria-label={`Remove ${item.name}`}
                    onClick={() => onRemove(item.id)}
                  >
                    Remove
                  </button>
                )}
              </th>
              <td className="bill-num">{item.quantity}</td>
              <td className="bill-num">{money(item.price)}</td>
              <td className="bill-num">{item.gst_percent}%</td>
              <td className="bill-num bill-amount">{money(item.amount)}</td>
            </tr>
          ))}
          {section.items.length === 0 && (
            <tr className="bill-empty-row">
              <td colSpan={5}>Nothing here.</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

function AddItem({ bill, isBusy, onAdd }) {
  const { data: options = [], error } = useLoad(() => call('pashu.app', 'options'))
  const [productId, setProductId] = useState('')
  const [quantity, setQuantity] = useState(1)
  const [petId, setPetId] = useState(bill.owner_pets[0]?.id || '')
  const product = options.find((option) => option.id === Number(productId))

  function add(event) {
    event.preventDefault()
    onAdd([product.id, Number(quantity), Number(petId) || false], () => {
      setProductId('')
      setQuantity(1)
    })
  }

  return (
    <form className="bill-add" onSubmit={add}>
      <label className="field bill-field">
        Add an item
        <select value={productId} onChange={(event) => setProductId(event.target.value)}>
          <option value="">Choose</option>
          {options.map((option) => (
            <option key={option.id} value={option.id} disabled={option.left !== false && option.left < 1}>
              {option.name}, {money(option.price)}
              {option.left !== false && `, ${option.left} left`}
            </option>
          ))}
        </select>
      </label>
      <label className="field bill-field">
        Qty
        <input
          type="number"
          required
          min="1"
          step="1"
          value={quantity}
          onChange={(event) => setQuantity(event.target.value)}
        />
      </label>
      {bill.owner_pets.length > 1 && (
        <label className="field bill-field">
          Pet
          <select value={petId} onChange={(event) => setPetId(event.target.value)}>
            {bill.owner_pets.map((pet) => (
              <option key={pet.id} value={pet.id}>
                {pet.name}
              </option>
            ))}
          </select>
        </label>
      )}
      <button type="submit" className="btn-secondary bill-grooming-btn" disabled={isBusy || !product}>
        Add
      </button>
      {error}
    </form>
  )
}

// Writes down money the front desk already received. Nobody is charged.
function PaymentForm({ label, amount, isFixed = false, isBusy, onPay }) {
  const [method, setMethod] = useState('upi')
  const [value, setValue] = useState(String(amount))
  const [reference, setReference] = useState('')

  function pay(event) {
    event.preventDefault()
    const details = { method, reference: reference.trim() || false }
    onPay(isFixed ? details : { ...details, amount: Number(value) })
  }

  return (
    <form className="bill-pay-form" onSubmit={pay}>
      <div className="bill-pay-row">
        <label className="field bill-field">
          Method
          <select value={method} onChange={(event) => setMethod(event.target.value)}>
            {Object.entries(METHODS).map(([key, name]) => (
              <option key={key} value={key}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label className="field bill-field">
          Amount (₹)
          <input
            type="number"
            required
            min="0.01"
            max={amount}
            step="0.01"
            disabled={isFixed}
            value={value}
            onChange={(event) => setValue(event.target.value)}
          />
        </label>
      </div>
      {method !== 'cash' && (
        <label className="field bill-field">
          {method === 'upi' ? 'UPI reference' : 'Card slip number'}
          <input type="text" maxLength={40} value={reference} onChange={(event) => setReference(event.target.value)} />
        </label>
      )}
      <button type="submit" className="btn bill-action-btn" disabled={isBusy}>
        {label}
      </button>
    </form>
  )
}

// Design: docs/design/5-bill.png
function Bill() {
  const id = Number(useParams().billId)
  const { data: bill, error, setData } = useLoad(() => call('sale.order', 'get_bill', [[id]]), id)
  const action = useAction()

  if (!bill) {
    return (
      <Page title="Bill">
        <Messages error={error} isReady={false} />
      </Page>
    )
  }

  // Every bill API answers with the whole bill
  const change = (method, args = [], kwargs = {}, after) =>
    action.run(async () => {
      setData(await call('sale.order', method, [[id], ...args], kwargs))
      after?.()
    })

  const isOpen = bill.state === 'draft' || bill.state === 'advance_paid'
  const { isBusy } = action
  const half = Math.round(bill.total * 50) / 100

  return (
    <Page
      title={`Bill for ${bill.pets.join(' and ') || bill.owner.name}`}
      subtitle={`${bill.number}, ${shortDay(bill.day)}. ${bill.owner.name}, ${bill.owner.phone || 'no phone'}`}
      actions={
        <>
          <Link className="btn-secondary" to="/bills">
            All bills
          </Link>
          <span className={`bill-status-badge ${BILL_STATES[bill.state].badge}`} role="status">
            {BILL_STATES[bill.state].label}
          </span>
        </>
      }
    >
      <div className="bill-columns">
        <section className="card bill-card" aria-label="Bill items">
          {bill.sections.map((section) => (
            <Section
              key={section.key}
              section={section}
              canRemove={bill.state === 'draft'}
              isBusy={isBusy}
              onRemove={(itemId) => change('remove_item', [itemId])}
            />
          ))}
          {isOpen && (
            <AddItem bill={bill} isBusy={isBusy} onAdd={(args, after) => change('add_item', args, {}, after)} />
          )}

          <div className="bill-summary" aria-label="Bill totals">
            {bill.sections.map((section) => (
              <div className="bill-summary-row" key={section.key}>
                <span>{section.title}</span>
                <span>{money(section.subtotal)}</span>
              </div>
            ))}
            {[
              ['CGST', bill.cgst],
              ['SGST', bill.sgst],
              ['IGST', bill.igst],
            ]
              .filter(([name, amount]) => amount || name !== 'IGST')
              .map(([name, amount]) => (
                <div className="bill-summary-row" key={name}>
                  <span>{name}</span>
                  <span>{money(amount)}</span>
                </div>
              ))}
            <div className="bill-summary-row bill-summary-total">
              <span>Total</span>
              <span>{money(bill.total)}</span>
            </div>
            {bill.paid > 0 && (
              <>
                <div className="bill-summary-row">
                  <span>Paid</span>
                  <span>{money(bill.paid)}</span>
                </div>
                <div className="bill-summary-row">
                  <span>Still due</span>
                  <span>{money(bill.due)}</span>
                </div>
              </>
            )}
          </div>
        </section>

        <div className="bill-side-stack">
          <section className="card bill-side-card" aria-label="Payment">
            <h2 className="bill-card-title">Payment</h2>
            {action.error && (
              <div className="notice bad bill-inline-notice" role="alert">
                {action.error}
              </div>
            )}

            {isOpen && (
              <>
                <p className="bill-payment-desc">
                  Confirm the bill first. Items are then locked and stock goes down.
                </p>
                <button
                  type="button"
                  className="btn bill-action-btn"
                  disabled={isBusy}
                  onClick={() => change('confirm_bill')}
                >
                  Confirm bill
                </button>
              </>
            )}
            {bill.state === 'draft' && bill.has_stay && bill.total > 0 && (
              <>
                <p className="bill-payment-desc">Or take 50% now, and the rest at check-out.</p>
                <PaymentForm
                  key={half}
                  label="Take the advance"
                  amount={half}
                  isFixed
                  isBusy={isBusy}
                  onPay={(details) => change('pay_advance', [], details)}
                />
              </>
            )}
            {bill.state === 'to_pay' && (
              <PaymentForm
                key={bill.due}
                label="Record payment"
                amount={bill.due}
                isBusy={isBusy}
                onPay={(details) => change('pay', [], details)}
              />
            )}
            {bill.payments.map((payment, index) => (
              <div className="notice ok bill-inline-notice" role="status" key={`${payment.reference} ${index}`}>
                <strong>Received {money(payment.amount)}</strong> by {METHODS[payment.method] || payment.method},{' '}
                {shortDay(payment.day)}
                {payment.reference && ` (${payment.reference})`}
              </div>
            ))}
            {bill.pdf_url && (
              <a className="btn-secondary bill-action-btn" href={bill.pdf_url} target="_blank" rel="noreferrer">
                GST invoice (PDF)
              </a>
            )}
          </section>

          {bill.stock.length > 0 && (
            <section className="card bill-side-card" aria-label="Stock">
              <h2 className="bill-card-title">Stock</h2>
              <div className="bill-stock-list">
                {bill.stock.map((item) => (
                  <div className="bill-stock-item" key={item.product_id}>
                    <div className="bill-stock-info">
                      <span className="bill-stock-name">{item.product}</span>
                      <span className="bill-stock-batch">
                        {item.batch
                          ? `Batch ${item.batch}${item.expires_on ? `, expires ${shortDay(item.expires_on)}` : ''}`
                          : 'No batch left'}
                      </span>
                    </div>
                    <span className={`bill-stock-count${item.left <= 2 ? ' low' : ''}`}>{item.left}</span>
                  </div>
                ))}
              </div>
              <p className="bill-stock-note">The batch that expires first is used first.</p>
            </section>
          )}
        </div>
      </div>
    </Page>
  )
}

export default Bill
