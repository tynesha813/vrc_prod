import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { Field, Input, Button } from '../components/ui'

export default function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await register(email, password, name)
      navigate('/')
    } catch (err) {
      setError(err.message || 'Registration failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <form onSubmit={submit} className="bg-white border border-gray-200 rounded-xl w-full max-w-sm p-6">
        <div className="mb-6">
          <div className="text-sm font-semibold text-gray-900">Vendor Risk Center</div>
          <div className="text-xs text-gray-500 mt-0.5">Create your account</div>
        </div>

        <Field label="Name">
          <Input
            value={name}
            onChange={e => setName(e.target.value)}
            placeholder="Jane Doe"
            autoFocus
            required
          />
        </Field>
        <Field label="Email">
          <Input
            type="email"
            value={email}
            onChange={e => setEmail(e.target.value)}
            placeholder="you@company.com"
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
          {submitting ? 'Creating account…' : 'Create account'}
        </Button>

        <div className="text-xs text-gray-500 mt-4 text-center">
          Already have an account? <Link to="/login" className="text-brand-700 font-medium">Sign in</Link>
        </div>
      </form>
    </div>
  )
}
