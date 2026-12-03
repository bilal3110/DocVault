import { useState } from 'react'
import { ArrowRight, Info } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import AuthLayout from '../../components/auth/AuthLayout'
import FormField from '../../components/ui/FormField'
import { useAuth } from '../../context/AuthContext'

export default function LoginPage() {
  const [form, setForm] = useState({ username: '', password: '' })
  const [error, setError] = useState('')
  const { login } = useAuth()
  const navigate = useNavigate()

  const handleSubmit = (event) => {
    event.preventDefault()
    setError('')
    try {
      const user = login(form.username, form.password)
      navigate(user.role === 'admin' ? '/admin/users' : '/dashboard')
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <AuthLayout mode="login">
      <form onSubmit={handleSubmit} className="auth-form">
        {error && <div className="form-alert" role="alert">{error}</div>}
        <FormField label="Username" id="username" type="text" autoComplete="username" placeholder="Enter your username" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} required />
        <FormField label="Password" id="password" type="password" autoComplete="current-password" placeholder="Enter your password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required />
        <button className="primary-button" type="submit">Sign in <ArrowRight size={18} /></button>
        <div className="admin-hint"><Info size={16} /><span>Super admin: <strong>admin</strong> / <strong>admin</strong></span></div>
      </form>
    </AuthLayout>
  )
}
