// Shows an error, or "Loading" until the data is here.
function Messages({ error, isReady = true }) {
  if (error) {
    return (
      <div className="notice bad" role="alert">
        {error}
      </div>
    )
  }
  return isReady ? null : <p className="muted">Loading…</p>
}

export default Messages
