import { useEffect, useState } from 'react'
import { getSession, logIn, logOut } from '../odoo.js'
import ChoosePassword from '../pages/ChoosePassword.jsx'
import Login from '../pages/Login.jsx'
import { SessionContext } from './SessionContext.js'

// The secret part of a pet parent's invitation link
const getToken = () => window.location.hash.match(/^#\/join\/([^/]+)$/)?.[1]

// Shows the login screen to visitors, and the app to staff and pet parents.
function SessionProvider({ children }) {
  const [user, setUser] = useState(null) // null until Odoo answers
  const [error, setError] = useState('')
  const [token, setToken] = useState(getToken)

  useEffect(() => {
    getSession().then(
      (session) => setUser(session.user),
      (problem) => setError(problem.message),
    )
    const showLogin = () => setUser(false)
    const readToken = () => setToken(getToken())
    window.addEventListener('logged-out', showLogin)
    window.addEventListener('hashchange', readToken)
    return () => {
      window.removeEventListener('logged-out', showLogin)
      window.removeEventListener('hashchange', readToken)
    }
  }, [])

  if (token) {
    const open = async (login, password) => {
      const parent = await logIn(login, password)
      window.history.replaceState(null, '', '#/') // the link works only once
      setUser(parent)
      setToken(undefined)
    }
    return <ChoosePassword token={token} onLogin={open} />
  }
  if (user) {
    const session = {
      user,
      can: (...roles) => roles.some((role) => user.roles.includes(role)),
      logOut: () => logOut().finally(() => setUser(false)),
    }
    return <SessionContext.Provider value={session}>{children}</SessionContext.Provider>
  }
  if (user === false) {
    return <Login onLogin={async (login, password) => setUser(await logIn(login, password))} />
  }
  return (
    <main className="phone">
      {error ? <div className="notice bad" role="alert">{error}</div> : <p className="muted">Loading…</p>}
    </main>
  )
}

export default SessionProvider
