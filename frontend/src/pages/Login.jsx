import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { Field, Input, Button } from '../components/ui'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login(email, password)
      navigate('/')
    } catch (err) {
      setError(err.message || 'Login failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <form onSubmit={submit} className="bg-white border border-gray-200 rounded-xl w-full max-w-sm p-6">
        <div className="mb-6">
          <div className="text-sm font-semibold text-gray-900">Vendor Risk Center</div>
          <div className="text-xs text-gray-500 mt-0.5">Sign in to your account</div>
        </div>

        <Field label="Email">
          <Input
            type="email"
            value={email}
            onChange={e => setEmail(e.target.value)}
            placeholder="you@company.com"
            autoFocus
            required
          />
        </Field>
        <Field label="Password">
          <Input
            type="password"
            value={password}
            onChange={e => setPassword(e.target.value)}
            placeholder="••••••••"
            required
          />
        </Field>

        {error && <div className="text-xs text-red-600 mb-4">{error}</div>}

        <Button type="submit" variant="primary" className="w-full justify-center" disabled={submitting}>
          {submitting ? 'Signing in…' : 'Sign in'}
        </Button>

        <div className="text-xs text-gray-500 mt-4 text-center">
          Don't have an account? <Link to="/register" className="text-brand-700 font-medium">Register</Link>
        </div>
      </form>
    </div>
  )
}
