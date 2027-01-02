import { useState } from 'react'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import Pager from '../components/Pager.jsx'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import usePages from '../hooks/usePages.js'
import { call } from '../odoo.js'
import './Stock.css'

const STATUS = { low: ['bad', 'Low'], high: ['warn', 'High'], ok: ['ok', 'Fine'], no_limits: ['', 'No limits'] }

function Product({ product, onSaved }) {
  const text = (value) => (value === false ? '' : String(value))
  const [low, setLow] = useState(text(product.low))
  const [high, setHigh] = useState(text(product.high))
  const saving = useAction()
  const isChanged = low !== text(product.low) || high !== text(product.high)
  const [tone, label] = STATUS[product.status]

  function save() {
    saving.run(async () => {
      if (!low.trim() || !high.trim()) throw new Error('Enter both limits.')
      onSaved(await call('pashu.stock', 'set_limits', [product.id, Number(low), Number(high)]))
      window.dispatchEvent(new Event('stock-changed'))
    })
  }

  const limit = (value, change, name) => (
    <input
      type="number"
      min="0"
      step="any"
      className="stock-limit"
      aria-label={`${name} limit for ${product.name}`}
      value={value}
      onChange={(event) => change(event.target.value)}
      onKeyDown={(event) => event.key === 'Enter' && isChanged && save()}
    />
  )

  return (
    <tr>
      <th scope="row">
        {product.name}
        <div className="muted stock-type">{product.type}</div>
        {saving.error && (
          <div className="stock-error" role="alert">
            {saving.error}
          </div>
        )}
      </th>
      <td className="number">
        <strong>{product.left}</strong>
      </td>
      <td>
        <span className={`chip ${tone}`}>{label}</span>
      </td>
      <td>{limit(low, setLow, 'Low')}</td>
      <td>{limit(high, setHigh, 'High')}</td>
      <td>
        <button type="button" className="btn-secondary" disabled={!isChanged || saving.isBusy} onClick={save}>
          Save
        </button>
      </td>
    </tr>
  )
}

// The manager sets when a product counts as low or high. Outside the limits, a notification appears.
function Stock() {
  const { data: products, error, setData } = useLoad(() => call('pashu.stock', 'levels'))
  const { shown, pager } = usePages(products)
  const count = (status) => products.filter((product) => product.status === status).length

  return (
    <Page
      title="Stock"
      subtitle={products ? `${count('low')} low, ${count('high')} high, ${count('no_limits')} without limits` : ''}
    >
      <Messages error={error} isReady={Boolean(products)} />
      {products && (
        <section className="card">
          <p className="muted">
            You get a notification when a product has its low limit or less left, or more than its high limit. Expired
            batches don&apos;t count.
          </p>
          <div className="table-scroll">
            <table className="stock-table">
              <thead>
                <tr>
                  <th scope="col">Product</th>
                  <th scope="col" className="number">
                    Left
                  </th>
                  <th scope="col">Status</th>
                  <th scope="col">Low limit</th>
                  <th scope="col">High limit</th>
                  <th scope="col">
                    <span className="stock-hidden">Save</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {shown.map((product) => (
                  <Product key={product.id} product={product} onSaved={setData} />
                ))}
              </tbody>
            </table>
          </div>
          <Pager {...pager} />
        </section>
      )}
    </Page>
  )
}

export default Stock
