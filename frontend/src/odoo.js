// Calls our Odoo APIs. See docs/API.md for every API and what it returns.
//
//   const day = await call('pashu.appointment', 'free_slots', [serviceId, '2027-01-04', petId])
//   const bill = await call('sale.order', 'pay', [[billId]], { method: 'upi' })

export async function call(model, method, args = [], kwargs = {}) {
  const response = await fetch(`/web/dataset/call_kw/${model}/${method}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params: { model, method, args, kwargs } }),
  })
  if (!response.ok) throw new Error(`Odoo did not answer (${response.status}). Is it running?`)
  const { result, error } = await response.json()
  if (error?.code === 100) {
    // Not logged in, or the login expired
    window.location.href = `/web/login?redirect=${encodeURIComponent(window.location.pathname)}`
    return new Promise(() => {})
  }
  // Our rules write this message for the user, such as "This kennel is booked for those dates."
  if (error) throw new Error(error.data?.message || error.message)
  return result
}

// Lists rows from any table: list('pashu.pet', ['name', 'breed'], [['species', '=', 'dog']])
export const list = (model, fields, domain = [], options = {}) =>
  call(model, 'search_read', [domain, fields], options)
