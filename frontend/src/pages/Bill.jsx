import { useRef, useState } from 'react'
import Page from '../components/Page.jsx'
import './Bill.css'

const MEDICAL_ITEMS = [
  {
    id: 'consult',
    name: 'Vet consultation',
    qty: 1,
    price: 500,
    gstRate: 0,
    stockId: null,
  },
  {
    id: 'deworming',
    name: 'Deworming Tablet',
    qty: 2,
    price: 60,
    gstRate: 5,
    stockId: 'deworming',
  },
  {
    id: 'vaccine-7in1',
    name: '7-in-1 vaccine, dose 1',
    qty: 1,
    price: 800,
    gstRate: 5,
    stockId: 'vaccine-7in1',
  },
]

const GROOMING_ITEM = {
  id: 'grooming',
  name: 'Full Grooming Session',
  qty: 1,
  price: 1500,
  gstRate: 18,
}

const INITIAL_STOCK = [
  {
    id: 'vaccine-7in1',
    name: '7-in-1 Vaccine',
    batch: 'Batch SV-01, expires 8 Jan',
    available: 4,
  },
  {
    id: 'deworming',
    name: 'Deworming Tablet',
    batch: 'Batch DW-01',
    available: 130,
  },
]

const PAYMENT_METHODS = ['UPI', 'Cash', 'Card']
const AMOUNT_PATTERN = /^\d+(\.\d{1,2})?$/

function formatINR(value) {
  return `₹${Math.round(value).toLocaleString('en-IN')}`
}

function validateBillItems(medicalItems, groomingItems, stock) {
  const allItems = [...medicalItems, ...groomingItems]
  if (allItems.length === 0) {
    return 'Add at least one item before confirming the bill.'
  }

  for (const item of allItems) {
    if (item.qty < 1 || !Number.isFinite(item.qty)) {
      return `Invalid quantity for ${item.name}.`
    }
    if (item.price < 0 || !Number.isFinite(item.price)) {
      return `Invalid price for ${item.name}.`
    }
    if (item.gstRate < 0 || item.gstRate > 28) {
      return `Invalid GST rate for ${item.name}.`
    }
    if (item.stockId) {
      const batch = stock.find((s) => s.id === item.stockId)
      if (!batch || batch.available < item.qty) {
        return `Insufficient stock for ${item.name} (need ${item.qty}, have ${batch ? batch.available : 0}).`
      }
    }
  }

  return ''
}

function validatePayment(payment, total) {
  const errors = {}

  if (!PAYMENT_METHODS.includes(payment.method)) {
    errors.method = 'Select a valid payment method.'
  }

  const amtText = payment.amount.trim()
  if (!amtText) {
    errors.amount = 'Enter amount received.'
  } else if (!AMOUNT_PATTERN.test(amtText)) {
    errors.amount = 'Use a valid amount (max 2 decimals).'
  } else if (Number(amtText) < total) {
    errors.amount = `Must be at least ${formatINR(total)}.`
  }

  if (payment.method === 'UPI' || payment.method === 'Card') {
    const ref = payment.reference.trim()
    if (!ref) {
      errors.reference = payment.method === 'UPI' ? 'Enter UPI transaction ref.' : 'Enter last 4 digits or ref.'
    } else if (ref.length < 4) {
      errors.reference = 'Enter at least 4 characters.'
    } else if (ref.length > 40) {
      errors.reference = 'Keep reference under 40 characters.'
    }
  }

  return errors
}

// Design: docs/design/5-bill.png
function Bill() {
  const [status, setStatus] = useState('draft') // 'draft' | 'confirmed' | 'paid'
  const [hasGrooming, setHasGrooming] = useState(true)
  const [stock, setStock] = useState(INITIAL_STOCK)
  const [billError, setBillError] = useState('')
  const [payment, setPayment] = useState({
    method: 'UPI',
    amount: '',
    reference: '',
  })
  const [touched, setTouched] = useState({})
  const [paySubmitted, setPaySubmitted] = useState(false)

  const methodRef = useRef(null)
  const amountRef = useRef(null)
  const referenceRef = useRef(null)

  const groomingItems = hasGrooming ? [GROOMING_ITEM] : []

  const medicalSubtotal = MEDICAL_ITEMS.reduce((sum, item) => sum + item.qty * item.price, 0)
  const groomingSubtotal = groomingItems.reduce((sum, item) => sum + item.qty * item.price, 0)
  const medicalGst = MEDICAL_ITEMS.reduce(
    (sum, item) => sum + (item.qty * item.price * item.gstRate) / 100,
    0,
  )
  const groomingGst = groomingItems.reduce(
    (sum, item) => sum + (item.qty * item.price * item.gstRate) / 100,
    0,
  )

  const totalGst = medicalGst + groomingGst
  const cgst = totalGst / 2
  const sgst = totalGst / 2
  const total = medicalSubtotal + groomingSubtotal + totalGst

  const payErrors = validatePayment(payment, total)
  const showPayError = (field) => Boolean((touched[field] || paySubmitted) && payErrors[field])

  const handleToggleGrooming = () => {
    if (status !== 'draft') return
    setBillError('')
    setHasGrooming((prev) => !prev)
  }

  const handleConfirmBill = () => {
    if (status !== 'draft') return
    const validationMessage = validateBillItems(MEDICAL_ITEMS, groomingItems, stock)
    if (validationMessage) {
      setBillError(validationMessage)
      return
    }

    setBillError('')
    setStock((prev) =>
      prev.map((batch) => {
        const usedQty = MEDICAL_ITEMS.filter((item) => item.stockId === batch.id).reduce(
          (sum, item) => sum + item.qty,
          0,
        )
        return usedQty > 0 ? { ...batch, available: Math.max(0, batch.available - usedQty) } : batch
      }),
    )
    setPayment((prev) => ({ ...prev, amount: String(Math.round(total)) }))
    setTouched({})
    setPaySubmitted(false)
    setStatus('confirmed')
  }

  const handleRecordPayment = (e) => {
    e.preventDefault()
    setPaySubmitted(true)

    if (Object.keys(payErrors).length > 0) {
      const refMap = {
        method: methodRef,
        amount: amountRef,
        reference: referenceRef,
      }
      const firstInvalid = ['method', 'amount', 'reference'].find((key) => payErrors[key])
      if (firstInvalid && refMap[firstInvalid].current) {
        refMap[firstInvalid].current.focus()
      }
      return
    }

    setStatus('paid')
  }

  const handleReset = () => {
    setStatus('draft')
    setStock(INITIAL_STOCK)
    setBillError('')
    setPaySubmitted(false)
    setTouched({})
    setPayment({ method: 'UPI', amount: '', reference: '' })
  }

  const statusLabel = status === 'draft' ? 'Draft' : status === 'confirmed' ? 'Confirmed' : 'Paid'

  return (
    <Page
      title="Bill for Chiku"
      subtitle="Yash Solanki, 90000 00099. Filled in from the vet visit."
      actions={
        <span className={`bill-status-badge ${status}`} role="status">
          {statusLabel}
        </span>
      }
    >
      <div className="bill-columns">
        <section className="card bill-card" aria-label="Invoice breakdown">
          <div className="bill-section">
            <h2 className="bill-card-title">Medical and pharmacy</h2>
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
                {MEDICAL_ITEMS.map((item) => {
                  const amount = item.qty * item.price
                  return (
                    <tr key={item.id}>
                      <th scope="row" className="bill-item-name">
                        {item.name}
                      </th>
                      <td className="bill-num">{item.qty}</td>
                      <td className="bill-num">{formatINR(item.price)}</td>
                      <td className="bill-num">{item.gstRate}%</td>
                      <td className="bill-num bill-amount">{formatINR(amount)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          <div className="bill-section bill-section--grooming">
            <div className="bill-section-head">
              <h2 className="bill-card-title">Grooming and boarding</h2>
              <button
                type="button"
                className="btn-secondary bill-grooming-btn"
                disabled={status !== 'draft'}
                onClick={handleToggleGrooming}
              >
                {hasGrooming ? 'Remove grooming' : 'Add grooming'}
              </button>
            </div>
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
                {groomingItems.length > 0 ? (
                  groomingItems.map((item) => {
                    const amount = item.qty * item.price
                    return (
                      <tr key={item.id}>
                        <th scope="row" className="bill-item-name">
                          {item.name}
                        </th>
                        <td className="bill-num">{item.qty}</td>
                        <td className="bill-num">{formatINR(item.price)}</td>
                        <td className="bill-num">{item.gstRate}%</td>
                        <td className="bill-num bill-amount">{formatINR(amount)}</td>
                      </tr>
                    )
                  })
                ) : (
                  <tr className="bill-empty-row">
                    <td colSpan={5}>No grooming or boarding items added.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <div className="bill-summary" aria-label="Bill totals">
            <div className="bill-summary-row">
              <span>Medical and pharmacy</span>
              <span>{formatINR(medicalSubtotal)}</span>
            </div>
            <div className="bill-summary-row">
              <span>Grooming and boarding</span>
              <span>{formatINR(groomingSubtotal)}</span>
            </div>
            <div className="bill-summary-row">
              <span>CGST</span>
              <span>{formatINR(cgst)}</span>
            </div>
            <div className="bill-summary-row">
              <span>SGST</span>
              <span>{formatINR(sgst)}</span>
            </div>
            <div className="bill-summary-row bill-summary-total">
              <span>Total</span>
              <span>{formatINR(total)}</span>
            </div>
          </div>
        </section>

        <div className="bill-side-stack">
          <section className="card bill-side-card" aria-label="Payment">
            <h2 className="bill-card-title">Payment</h2>

            {status === 'draft' && (
              <>
                <p className="bill-payment-desc">
                  Confirm the bill first. Items are then locked and stock goes down.
                </p>
                {billError && (
                  <div className="notice bad bill-inline-notice" role="alert">
                    {billError}
                  </div>
                )}
                <button
                  type="button"
                  className="btn bill-action-btn"
                  onClick={handleConfirmBill}
                >
                  Confirm bill
                </button>
              </>
            )}

            {status === 'confirmed' && (
              <form className="bill-pay-form" onSubmit={handleRecordPayment} noValidate>
                <p className="bill-payment-desc">
                  Bill confirmed and stock updated. Record payment below.
                </p>

                <div className="bill-pay-row">
                  <label
                    className={`field bill-field${showPayError('method') ? ' has-error' : ''}`}
                  >
                    Method
                    <select
                      ref={methodRef}
                      value={payment.method}
                      aria-invalid={showPayError('method')}
                      onBlur={() => setTouched((prev) => ({ ...prev, method: true }))}
                      onChange={(e) =>
                        setPayment((prev) => ({ ...prev, method: e.target.value, reference: '' }))
                      }
                    >
                      {PAYMENT_METHODS.map((method) => (
                        <option key={method} value={method}>
                          {method}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label
                    className={`field bill-field${showPayError('amount') ? ' has-error' : ''}`}
                  >
                    Amount (₹)
                    <input
                      ref={amountRef}
                      type="text"
                      inputMode="decimal"
                      aria-invalid={showPayError('amount')}
                      aria-describedby={showPayError('amount') ? 'bill-amount-error' : undefined}
                      value={payment.amount}
                      onBlur={() => setTouched((prev) => ({ ...prev, amount: true }))}
                      onChange={(e) => setPayment((prev) => ({ ...prev, amount: e.target.value }))}
                    />
                    {showPayError('amount') && (
                      <span id="bill-amount-error" className="bill-field-error" role="alert">
                        {payErrors.amount}
                      </span>
                    )}
                  </label>
                </div>

                {(payment.method === 'UPI' || payment.method === 'Card') && (
                  <label
                    className={`field bill-field${showPayError('reference') ? ' has-error' : ''}`}
                  >
                    {payment.method === 'UPI' ? 'UPI reference' : 'Card ref / last 4 digits'}
                    <input
                      ref={referenceRef}
                      type="text"
                      maxLength={40}
                      placeholder={payment.method === 'UPI' ? 'e.g. UTR123456' : 'e.g. 4242'}
                      aria-invalid={showPayError('reference')}
                      aria-describedby={showPayError('reference') ? 'bill-ref-error' : undefined}
                      value={payment.reference}
                      onBlur={() => setTouched((prev) => ({ ...prev, reference: true }))}
                      onChange={(e) =>
                        setPayment((prev) => ({ ...prev, reference: e.target.value }))
                      }
                    />
                    {showPayError('reference') && (
                      <span id="bill-ref-error" className="bill-field-error" role="alert">
                        {payErrors.reference}
                      </span>
                    )}
                  </label>
                )}

                <button type="submit" className="btn bill-action-btn">
                  Mark as paid
                </button>
              </form>
            )}

            {status === 'paid' && (
              <>
                <div className="notice ok bill-inline-notice" role="status">
                  <strong>Paid {formatINR(Number(payment.amount))}.</strong> Recorded via{' '}
                  {payment.method}
                  {payment.reference.trim() ? ` (${payment.reference.trim()})` : ''}.
                </div>
                <button
                  type="button"
                  className="btn-secondary bill-action-btn"
                  onClick={handleReset}
                >
                  Reopen as draft
                </button>
              </>
            )}
          </section>

          <section className="card bill-side-card" aria-label="Stock">
            <h2 className="bill-card-title">Stock</h2>
            <div className="bill-stock-list">
              {stock.map((item) => (
                <div className="bill-stock-item" key={item.id}>
                  <div className="bill-stock-info">
                    <span className="bill-stock-name">{item.name}</span>
                    <span className="bill-stock-batch">{item.batch}</span>
                  </div>
                  <span className={`bill-stock-count${item.available <= 2 ? ' low' : ''}`}>
                    {item.available}
                  </span>
                </div>
              ))}
            </div>
            <p className="bill-stock-note">The batch that expires first is used first.</p>
          </section>
        </div>
      </div>
    </Page>
  )
}

export default Bill
