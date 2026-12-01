import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import toast from 'react-hot-toast'
import QuillLogo from '@/components/ui/QuillLogo'
import PasswordInput from '@/components/auth/PasswordInput'
import { api, detailMessage } from '@/lib/api'

export default function ResetPassword() {
  const [params] = useSearchParams()
  // Read once, then drop the token from the address bar and browser history.
  const [token] = useState(() => params.get('token') || '')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  useEffect(() => {
    if (params.has('token')) window.history.replaceState(null, '', '/reset-password')
  }, [params])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (password !== confirm) {
      toast.error("The two passwords don't match.")
      return
    }
    setLoading(true)
    try {
      await api.post('/account/reset-password', { token, password })
      toast.success('Password changed. Log in with your new password.')
      navigate('/login')
    } catch (err: any) {
      toast.error(detailMessage(err.response?.data?.detail, 'Could not reset your password.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-paper flex items-center justify-center px-6">
      <div className="w-full max-w-sm">
        <div className="mb-8">
          <Link to="/"><QuillLogo size="lg" /></Link>
        </div>
        <div className="card p-8">
          <h1 className="font-display text-display-xs font-semibold mb-6">Choose a new password</h1>
          {!token ? (
            <p className="text-study-400">
              This link is missing its reset code.{' '}
              <Link to="/forgot-password" className="text-seal hover:underline">Request a new link</Link>.
            </p>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label htmlFor="new-password" className="block text-sm text-study-400 mb-1.5">New password</label>
                <PasswordInput
                  id="new-password"
                  autoComplete="new-password"
                  required
                  minLength={15}
                  maxLength={64}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input-field w-full"
                  placeholder="At least 15 characters"
                />
              </div>
              <div>
                <label htmlFor="confirm-password" className="block text-sm text-study-400 mb-1.5">Type it again</label>
                <PasswordInput
                  id="confirm-password"
                  autoComplete="new-password"
                  required
                  minLength={15}
                  maxLength={64}
                  value={confirm}
                  onChange={(e) => setConfirm(e.target.value)}
                  className="input-field w-full"
                />
              </div>
              <p className="text-xs text-study-300">This signs you out on every other device.</p>
              <button type="submit" disabled={loading} className="btn-primary w-full mt-2">
                {loading ? 'Saving…' : 'Save new password'}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
