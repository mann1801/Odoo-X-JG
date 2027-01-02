import { NavLink } from 'react-router-dom'
import useSession from '../context/useSession.js'
import { screens } from '../screens.js'

function SideMenu() {
  const { user, can, logOut } = useSession()
  return (
    <nav className="side-menu" aria-label="Main menu">
      <div className="brand">
        <strong>PashuMitra</strong>
        <span>Pet care, Ahmedabad</span>
      </div>
      <div className="side-links">
        {screens
          .filter((screen) => can(...screen.roles))
          .map((screen) => (
            <NavLink key={screen.to} to={screen.to} end={screen.to === '/'}>
              {screen.label}
            </NavLink>
          ))}
      </div>
      <div className="side-footer">
        <strong>{user.role_name}</strong>
        {user.name !== user.role_name && <span>{user.name}</span>}
        <button type="button" onClick={logOut}>
          Log out
        </button>
      </div>
    </nav>
  )
}

export default SideMenu
