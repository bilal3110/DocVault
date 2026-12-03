import { LayoutDashboard, LogOut, ScrollText, ShieldCheck, Users } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'

export default function AppShell({ title, subtitle, children }) {
  const { currentUser, logout } = useAuth()
  const isAdmin = currentUser.role === 'admin'
  const initials = currentUser.name
    .split(' ')
    .filter(Boolean)
    .map((part) => part[0])
    .slice(0, 2)
    .join('')
    .toUpperCase()

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div>
          <div className="brand"><span className="brand-mark"><ShieldCheck size={20} /></span><span>DOC VAULT</span></div>
          <nav className="nav-list" aria-label="Main navigation">
            {isAdmin ? (
              <>
                <NavLink to="/admin/users"><Users size={18} /> Registered users</NavLink>
                <NavLink to="/admin/audit-logs"><ScrollText size={18} /> Audit logs</NavLink>
              </>
            ) : (
              <NavLink to="/dashboard"><LayoutDashboard size={18} /> Dashboard</NavLink>
            )}
          </nav>
        </div>
        <button className="logout-button" onClick={() => logout()}><LogOut size={18} /> Sign out</button>
      </aside>

      <div className="content-area">
        <header className="topbar">
          <div><h1>{title}</h1><p>{subtitle}</p></div>
          <div className="profile">
            <span className="avatar">{initials}</span>
            <div>
              <strong>{currentUser.name}</strong>
              <span>{isAdmin ? 'Administrator' : `@${currentUser.username} · ${currentUser.role}`}</span>
            </div>
          </div>
        </header>
        <main className="page-content">{children}</main>
      </div>
    </div>
  )
}
