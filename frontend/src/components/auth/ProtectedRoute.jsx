import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'

export default function ProtectedRoute({ adminOnly = false, children }) {
  const { currentUser, loading } = useAuth()

  if (loading) {
    return (
      <div className="session-loader" role="status" aria-live="polite">
        Verifying your DocVault session…
      </div>
    )
  }

  if (!currentUser) return <Navigate to="/login" replace />
  if (adminOnly && currentUser.role !== 'admin') return <Navigate to="/dashboard" replace />

  return children || <Outlet />
}
