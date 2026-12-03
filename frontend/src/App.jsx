import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './context/AuthContext'
import ProtectedRoute from './components/auth/ProtectedRoute'
import LoginPage from './pages/auth/LoginPage'
import SignupPage from './pages/auth/SignupPage'
import DashboardPage from './pages/dashboard/DashboardPage'
import UsersPage from './pages/admin/UsersPage'

export default function App() {
  const { currentUser } = useAuth()

  return (
    <Routes>
      <Route path="/" element={<Navigate to={currentUser ? (currentUser.role === 'admin' ? '/admin/users' : '/dashboard') : '/login'} replace />} />
      <Route path="/login" element={currentUser ? <Navigate to={currentUser.role === 'admin' ? '/admin/users' : '/dashboard'} replace /> : <LoginPage />} />
      <Route path="/signup" element={currentUser ? <Navigate to="/dashboard" replace /> : <SignupPage />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/admin/users" element={<ProtectedRoute adminOnly><UsersPage /></ProtectedRoute>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
