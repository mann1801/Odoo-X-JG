import { useEffect, useState } from 'react'
import { getSession, logIn, logOut } from '../odoo.js'
import Login from '../pages/Login.jsx'
import { SessionContext } from './SessionContext.js'

// Shows the login screen to visitors, and the app to staff.
function SessionProvider({ children }) {
  const [user, setUser] = useState(null) // null until Odoo answers
  const [error, setError] = useState('')

  useEffect(() => {
    getSession().then(
      (session) => setUser(session.user),
      (problem) => setError(problem.message),
    )
    const showLogin = () => setUser(false)
    window.addEventListener('logged-out', showLogin)
    return () => window.removeEventListener('logged-out', showLogin)
  }, [])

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
