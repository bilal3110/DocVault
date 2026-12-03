import { ShieldCheck, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function AuthLayout({ children, mode }) {
  const isLogin = mode === 'login'
  return (
    <main className="auth-page">
      <div className="ambient-orb orb-one" aria-hidden="true" />
      <div className="ambient-orb orb-two" aria-hidden="true" />
      <div className="ambient-orb orb-three" aria-hidden="true" />
      <section className="auth-story" aria-label="Product introduction">
        <Link to="/" className="brand brand-light">
          <span className="brand-mark"><ShieldCheck size={20} /></span>
          <span>DOC VAULT</span>
        </Link>
        <div className="story-content">
          <div className="eyebrow"><Sparkles size={14} /> Simple. Secure. Yours.</div>
          <h1>Your documents.<br />Protected beautifully.</h1>
          <p>Upload, protect, and share important files from one calm and secure workspace.</p>
        </div>
        <p className="story-footer"><span className="live-dot" /> Your secure vault is ready</p>
      </section>

      <section className="auth-panel">
        <div className="mobile-brand">
          <span className="brand-mark"><ShieldCheck size={20} /></span>
          <span>DOC VAULT</span>
        </div>
        <div className="auth-card">
          <div className="auth-heading">
            <span className="section-label">{isLogin ? 'Welcome back' : 'Get started'}</span>
            <h2>{isLogin ? 'Sign in to your account' : 'Create your account'}</h2>
            <p>{isLogin ? 'Enter your details to continue to your workspace.' : 'A few details and your workspace is ready.'}</p>
          </div>
          {children}
          <p className="auth-switch">
            {isLogin ? "Don't have an account?" : 'Already have an account?'}{' '}
            <Link to={isLogin ? '/signup' : '/login'}>{isLogin ? 'Create account' : 'Sign in'}</Link>
          </p>
        </div>
      </section>
    </main>
  )
}
