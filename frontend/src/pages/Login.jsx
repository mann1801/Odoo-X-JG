import './Login.css'

// Visual-only Login screen using the shared colors and controls from index.css.
function Login() {
  return (
    <main className="login-screen">
      <section className="card login-card" aria-labelledby="login-title">
        <header className="login-header">
          <h1 id="login-title">PashuMitra</h1>
          <p className="muted">Log in to the clinic</p>
        </header>

        <label className="field">
          Email
          <input
            type="email"
            defaultValue="desk@pashumitra.test"
            autoComplete="email"
            readOnly
          />
        </label>

        <label className="field">
          Password
          <input type="password" autoComplete="current-password" readOnly />
        </label>

        <button type="button" className="btn login-submit">
          Log in
        </button>
      </section>
    </main>
  )
}

export default Login
