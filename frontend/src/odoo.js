// Calls our Odoo APIs. See docs/API.md for every API and what it returns.
//
//   const day = await call('pashu.appointment', 'free_slots', [serviceId, '2027-01-04', petId])
//   const bill = await call('sale.order', 'pay', [[billId]], { method: 'upi' })

async function post(path, params) {
  let response
  try {
    response = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params }),
    })
  } catch {
    throw new Error('Odoo did not answer. Check that it is running, then try again.')
  }
  if (!response.ok) throw new Error(`Odoo did not answer (${response.status}). Is it running?`)
  const { result, error } = await response.json()
  if (!error) return result
  if (error.data?.name === 'odoo.exceptions.AccessError') throw new Error("Your role can't do this. Ask a manager.")
  // Our rules write this message for the user, such as "This kennel is booked for those dates."
  const problem = new Error(error.data?.message || error.message)
  problem.code = error.code
  throw problem
}

export async function call(model, method, args = [], kwargs = {}) {
  try {
    return await post(`/web/dataset/call_kw/${model}/${method}`, { model, method, args, kwargs })
  } catch (error) {
    if (error.code !== 100) throw error
    // Not logged in, or the login expired: SessionProvider shows the login screen
    window.dispatchEvent(new Event('logged-out'))
    return new Promise(() => {})
  }
}

// Lists rows from any table: list('pashu.pet', ['name', 'breed'], [['species', '=', 'dog']])
export const list = (model, fields, domain = [], options = {}) =>
  call(model, 'search_read', [domain, fields], options)

// { db, user }: user is false for a visitor, or { id, name, roles, role_name }. A pet parent's role is 'pet_parent'
export const getSession = () => post('/pashumitra/session', {})

export async function logIn(name, password) {
  // Pet parents log in with their phone number: +91 90000 00001 and 9000000001 are the same
  const login = /^[+\d\s()-]{10,}$/.test(name) ? name.replace(/\D/g, '').slice(-10) : name
  const { db } = await getSession()
  try {
    const { uid } = await post('/web/session/authenticate', { db, login, password })
    if (!uid) throw new Error('This account uses a second login step. Log in at /web/login first.')
  } catch (error) {
    throw error.message === 'Access Denied' ? new Error('Wrong email or password.') : error
  }
  return (await getSession()).user
}

// The link a pet parent gets from the front desk: { name, login }
export const getInvitation = (token) => post('/pashumitra/invitation', { token })
export const choosePassword = (token, password) => post('/pashumitra/choose_password', { token, password })

export const logOut = () => post('/web/session/destroy', {})
