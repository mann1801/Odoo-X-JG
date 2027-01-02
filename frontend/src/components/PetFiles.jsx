import { useState } from 'react'
import { readFile, readPhoto } from '../files.js'
import useAction from '../hooks/useAction.js'
import { call } from '../odoo.js'
import FileButton from './FileButton.jsx'
import Messages from './Messages.jsx'

// The pet's photo and vaccination certificates. The pet parent sees them on the health card.
function PetFiles({ card, canEdit, onSaved }) {
  const [removing, setRemoving] = useState(null) // the file to confirm
  const { run, isBusy, error } = useAction()
  const files = card.documents

  const savePhoto = (file) =>
    run(async () => {
      await call('pashu.pet', 'save_photo', [[card.id], await readPhoto(file)])
      onSaved()
    })
  const addCertificate = (file) =>
    run(async () => {
      await call('pashu.pet', 'add_certificate', [[card.id], file.name, await readFile(file)])
      onSaved()
    })
  const remove = (file) =>
    run(async () => {
      await call('pashu.pet', 'remove_certificate', [[card.id], file.id])
      setRemoving(null)
      onSaved()
    })

  return (
    <div className="pets-section">
      <h3 className="pets-section-title">Photo and certificates</h3>
      {files.map((file) => (
        <div className="pets-file" key={file.id}>
          <a href={file.url}>{file.name}</a>
          {canEdit &&
            (removing === file.id ? (
              <span className="pets-file-confirm">
                Remove for good?
                <button type="button" className="pets-clear-btn" disabled={isBusy} onClick={() => remove(file)}>
                  Yes, remove
                </button>
                <button type="button" className="pets-clear-btn" onClick={() => setRemoving(null)}>
                  Keep
                </button>
              </span>
            ) : (
              <button
                type="button"
                className="pets-clear-btn"
                aria-label={`Remove ${file.name}`}
                onClick={() => setRemoving(file.id)}
              >
                Remove
              </button>
            ))}
        </div>
      ))}
      {files.length === 0 && <p className="muted">No certificates yet.</p>}
      {canEdit && (
        <div className="pets-detail-actions">
          <FileButton
            label={card.photo_url ? 'Change photo' : 'Add photo'}
            accept="image/*"
            disabled={isBusy}
            onPick={savePhoto}
          />
          <FileButton
            label="Add certificate"
            accept="application/pdf,image/jpeg,image/png,image/webp"
            disabled={isBusy}
            onPick={addCertificate}
          />
          {isBusy && (
            <span className="muted" role="status">
              Saving…
            </span>
          )}
        </div>
      )}
      <Messages error={error} />
    </div>
  )
}

export default PetFiles
