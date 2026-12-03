import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './context/AuthContext'
import ProtectedRoute from './components/auth/ProtectedRoute'
import LoginPage from './pages/auth/LoginPage'
import SignupPage from './pages/auth/SignupPage'
import DashboardPage from './pages/dashboard/DashboardPage'
import UsersPage from './pages/admin/UsersPage'
import AuditLogsPage from './pages/admin/AuditLogsPage'

export default function App() {
  const { currentUser, loading } = useAuth()

  if (loading) {
    return (
      <div className="session-loader" role="status" aria-live="polite">
        Loading DocVault…
      </div>
    )
  }

  const defaultHome = currentUser
    ? (currentUser.role === 'admin' ? '/admin/users' : '/dashboard')
    : '/login'

  return (
    <Routes>
      <Route path="/" element={<Navigate to={defaultHome} replace />} />
      <Route path="/login" element={currentUser ? <Navigate to={defaultHome} replace /> : <LoginPage />} />
      <Route path="/signup" element={currentUser ? <Navigate to={defaultHome} replace /> : <SignupPage />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/admin/users" element={<ProtectedRoute adminOnly><UsersPage /></ProtectedRoute>} />
        <Route path="/admin/audit-logs" element={<ProtectedRoute adminOnly><AuditLogsPage /></ProtectedRoute>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
