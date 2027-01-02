import SideMenu from './SideMenu.jsx'

// The frame around every staff screen: side menu, title, and buttons on the right.
function Page({ title, subtitle, actions, children }) {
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
    </div>
  )
}

export default Page
