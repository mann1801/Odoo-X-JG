import { useState } from 'react'
import Messages from '../components/Messages.jsx'
import useAction from '../hooks/useAction.js'
import useLoad from '../hooks/useLoad.js'
import { choosePassword, getInvitation } from '../odoo.js'
import './Login.css'

// A pet parent opens the link from the front desk, and chooses a password: /pashumitra#/join/<token>
function ChoosePassword({ token, onLogin }) {
  const { data: invitation, error: linkError } = useLoad(() => getInvitation(token), token)
  const [password, setPassword] = useState('')
  const [again, setAgain] = useState('')
  const { run, isBusy, error } = useAction()

  return (
    <main className="login-screen">
      <section className="card login-card" aria-labelledby="join-title">
        <header className="login-header">
          <h1 id="join-title">PashuMitra</h1>
          <p className="muted">See your pets and book visits</p>
        </header>
        <Messages error={linkError} isReady={Boolean(invitation)} />
        {invitation && (
          <form
            className="login-form"
            onSubmit={(event) => {
              event.preventDefault()
              run(async () => {
                if (password !== again) throw new Error('The two passwords are different.')
                await choosePassword(token, password)
                await onLogin(invitation.login, password)
              })
            }}
          >
            <p>
              Hello {invitation.name}. Choose a password. You will log in with your phone number,{' '}
              <strong>{invitation.login}</strong>.
            </p>
            <input type="hidden" autoComplete="username" value={invitation.login} readOnly />
            <label className="field">
              Password (at least 8 characters)
              <input
                type="password"
                required
                autoFocus
                minLength="8"
                autoComplete="new-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </label>
            <label className="field">
              Same password again
              <input
                type="password"
                required
                autoComplete="new-password"
                value={again}
                onChange={(event) => setAgain(event.target.value)}
              />
            </label>
            <Messages error={error} />
            <button type="submit" className="btn login-submit" disabled={isBusy}>
              {isBusy ? 'Saving…' : 'Save and open'}
            </button>
          </form>
        )}
      </section>
    </main>
  )
}

export default ChoosePassword
