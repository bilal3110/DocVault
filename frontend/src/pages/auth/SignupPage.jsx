import { useState } from 'react'
import { ArrowRight } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import AuthLayout from '../../components/auth/AuthLayout'
import FormField from '../../components/ui/FormField'
import { useAuth } from '../../context/AuthContext'

const initialForm = { name: '', username: '', email: '', password: '' }

export default function SignupPage() {
  const [form, setForm] = useState(initialForm)
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const { signup } = useAuth()
  const navigate = useNavigate()

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    if (form.password.length < 6) return setError('Password must be at least 6 characters.')
    setSubmitting(true)
    try {
      await signup(form)
      navigate('/login', { replace: true, state: { registered: true } })
    } catch (err) {
      setError(err.message || 'Unable to create account.')
    } finally {
      setSubmitting(false)
    }
  }

  const update = (field) => (event) => setForm({ ...form, [field]: event.target.value })

  return (
    <AuthLayout mode="signup">
      <form onSubmit={handleSubmit} className="auth-form">
        {error && <div className="form-alert" role="alert">{error}</div>}
        <div className="field-row">
          <FormField
            label="Full name"
            id="name"
            type="text"
            autoComplete="name"
            placeholder="Alex Morgan"
            value={form.name}
            onChange={update('name')}
            required
          />
          <FormField
            label="Username"
            id="username"
            type="text"
            autoComplete="username"
            placeholder="alexmorgan"
            value={form.username}
            onChange={update('username')}
            required
          />
        </div>
        <FormField
          label="Email address"
          id="email"
          type="email"
          autoComplete="email"
          placeholder="alex@example.com"
          value={form.email}
          onChange={update('email')}
          required
        />
        <FormField
          label="Password"
          id="password"
          type="password"
          autoComplete="new-password"
          placeholder="At least 6 characters"
          minLength="6"
          value={form.password}
          onChange={update('password')}
          required
        />
        <button className="primary-button" type="submit" disabled={submitting}>
          {submitting ? 'Creating account…' : <>Create account <ArrowRight size={18} /></>}
        </button>
      </form>
    </AuthLayout>
  )
}
