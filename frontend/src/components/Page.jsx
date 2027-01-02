import { useLocation } from 'react-router-dom'
import useSession from '../context/useSession.js'
import SideMenu from './SideMenu.jsx'
import StockNotices from './StockNotices.jsx'

// The frame around every staff screen: side menu, title, and buttons on the right.
function Page({ title, subtitle, actions, children }) {
  const { can } = useSession()
  const { pathname } = useLocation() // the Stock screen shows the same itself
  return (
    <div className="layout">
      <SideMenu />
      <main className="page">
        <header className="page-header">
          <div>
            <h1>{title}</h1>
            {subtitle && <p className="muted">{subtitle}</p>}
          </div>
          {actions && <div className="actions">{actions}</div>}
        </header>
        {children}
      </main>
      {can('manager') && pathname !== '/stock' && <StockNotices />}
    </div>
  )
}

export default Page
