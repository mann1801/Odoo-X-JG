import useSession from '../context/useSession.js'

// For someone with an Odoo login whom the manager hasn't given a clinic role yet.
function NoRole() {
  const { user, logOut } = useSession()
  return (
    <main className="phone">
      <h1>Almost there, {user.name}</h1>
      <section className="card">
        <p>
          Your login works, but it has no clinic role yet. Ask a manager to open Odoo, go to Settings, then Users, and
          choose your PashuMitra role.
        </p>
        <button type="button" className="btn-secondary" onClick={logOut}>
          Log out
        </button>
      </section>
    </main>
  )
}

export default NoRole
