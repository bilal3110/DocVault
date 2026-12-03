import { useState } from 'react'
import { ArrowRight, Info } from 'lucide-react'
import { useLocation, useNavigate } from 'react-router-dom'
import AuthLayout from '../../components/auth/AuthLayout'
import FormField from '../../components/ui/FormField'
import { useAuth } from '../../context/AuthContext'

export default function LoginPage() {
  const [form, setForm] = useState({ username: '', password: '' })
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const { login, sessionNotice, clearSessionNotice } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const signupSuccess = location.state?.registered

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    clearSessionNotice()
    setSubmitting(true)
    try {
      const user = await login(form.username, form.password)
      navigate(user.role === 'admin' ? '/admin/users' : '/dashboard', { replace: true })
    } catch (err) {
      setError(err.message || 'Unable to sign in.')
    } finally {
      setSubmitting(false)
    }
  }

  const displayError = error || sessionNotice

  return (
    <AuthLayout mode="login">
      <form onSubmit={handleSubmit} className="auth-form">
        {signupSuccess && !displayError && (
          <div className="form-success" role="status">
            Account created successfully. Sign in to access your vault.
          </div>
        )}
        {displayError && <div className="form-alert" role="alert">{displayError}</div>}
        <FormField
          label="Username"
          id="username"
          type="text"
          autoComplete="username"
          placeholder="Enter your username"
          value={form.username}
          onChange={(e) => setForm({ ...form, username: e.target.value })}
          required
        />
        <FormField
          label="Password"
          id="password"
          type="password"
          autoComplete="current-password"
          placeholder="Enter your password"
          value={form.password}
          onChange={(e) => setForm({ ...form, password: e.target.value })}
          required
        />
        <button className="primary-button" type="submit" disabled={submitting}>
          {submitting ? 'Signing in…' : <>Sign in <ArrowRight size={18} /></>}
        </button>
        <div className="admin-hint">
          <Info size={16} />
          <span>Super admin: <strong>admin</strong> / <strong>admin</strong></span>
        </div>
      </form>
    </AuthLayout>
  )
}
