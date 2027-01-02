import { useState } from 'react'
import useAction from '../hooks/useAction.js'
import { call } from '../odoo.js'
import Messages from './Messages.jsx'

// The front desk gives a pet parent a login. Odoo makes a link where the parent chooses a password.
function ParentLogin({ owner }) {
  const [invite, setInvite] = useState(null)
  const [isCopied, setCopied] = useState(false)
  const { run, isBusy, error } = useAction()
  const isLocal = ['localhost', '127.0.0.1'].includes(window.location.hostname)
  const link = invite && `${window.location.origin}/pashumitra#/join/${invite.token}`

  function create() {
    run(async () => {
      setInvite(await call('res.partner', 'invite_to_app', [[owner.id]]))
      setCopied(false)
    })
  }

  return (
    <>
      <div className="pets-detail-actions">
        <button type="button" className="btn-secondary pets-action-btn" disabled={isBusy} onClick={create}>
          {owner.has_login || invite ? 'New password link' : 'Give pet parent a login'}
        </button>
      </div>
      <Messages error={error} />
      {invite && (
        <div className="notice ok pets-invite" role="status">
          <p>
            <strong>Login: {invite.login}</strong> (the phone number). Share this link with {invite.name}. They choose
            their own password there. It works once, for 6 days.
          </p>
          <input type="text" readOnly aria-label="Link for the pet parent" value={link} onFocus={(event) => event.target.select()} />
          <div className="pets-detail-actions">
            <button
              type="button"
              className="btn pets-action-btn"
              onClick={() => run(async () => {
                if (!navigator.clipboard) throw new Error('Select the link above and copy it.')
                await navigator.clipboard.writeText(link)
                setCopied(true)
              })}
            >
              {isCopied ? 'Copied' : 'Copy link'}
            </button>
          </div>
          {isLocal && (
            <p>This link only opens on this computer. For a phone, open PashuMitra with the computer's network address.</p>
          )}
        </div>
      )}
    </>
  )
}

export default ParentLogin
