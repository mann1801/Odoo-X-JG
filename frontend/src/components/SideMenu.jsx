import { NavLink } from 'react-router-dom'

const links = [
  { to: '/', label: 'Enquiries' },
  { to: '/bookings', label: 'Bookings' },
  { to: '/appointments', label: 'Appointments' },
  { to: '/visit', label: 'Vet visit' },
  { to: '/boarding', label: 'Boarding' },
  { to: '/bills', label: 'Bills' },
  { to: '/pets', label: 'Pets and owners' },
  { to: '/dashboard', label: 'Dashboard' },
]

function SideMenu() {
  return (
    <nav className="side-menu" aria-label="Main menu">
      <div className="brand">
        <strong>PashuMitra</strong>
        <span>Pet care, Ahmedabad</span>
      </div>
      <div className="side-links">
        {links.map((link) => (
          <NavLink key={link.to} to={link.to} end>
            {link.label}
          </NavLink>
        ))}
      </div>
      <a className="back-to-odoo" href="/odoo">
        Open Odoo
      </a>
    </nav>
  )
}

export default SideMenu
