import { useState } from 'react'
import useAction from '../hooks/useAction.js'
import './Login.css'

// Staff use the same email and password as in Odoo. Pet parents use their phone number.
function Login({ onLogin }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const { run, isBusy, error } = useAction()

  return (
    <main className="login-screen">
      <section className="card login-card" aria-labelledby="login-title">
        <header className="login-header">
          <h1 id="login-title">PashuMitra</h1>
          <p className="muted">For clinic staff and pet parents</p>
        </header>

        <form
          className="login-form"
          onSubmit={(event) => {
            event.preventDefault()
            run(() => onLogin(email.trim(), password))
          }}
        >
          <label className="field">
            Email or phone number
            <input
              type="text"
              required
              autoFocus
              autoComplete="username"
              autoCapitalize="none"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>

          <label className="field">
            Password
            <input
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>

          {error && (
            <div className="notice bad" role="alert">
              {error}
            </div>
          )}

          <button type="submit" className="btn login-submit" disabled={isBusy}>
            {isBusy ? 'Logging in…' : 'Log in'}
          </button>
          <p className="muted">Forgot your password? Ask the clinic for a new link.</p>
        </form>
      </section>
    </main>
  )
}

export default Login
