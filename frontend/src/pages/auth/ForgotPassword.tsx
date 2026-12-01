import { useState } from 'react'
import { Link } from 'react-router-dom'
import toast from 'react-hot-toast'
import QuillLogo from '@/components/ui/QuillLogo'
import { api, detailMessage } from '@/lib/api'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(false)
  const [sent, setSent] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      await api.post('/account/forgot-password', { email })
      setSent(true)
    } catch (err: any) {
      toast.error(detailMessage(err.response?.data?.detail, 'Something went wrong. Please try again.'))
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
          <h1 className="font-display text-display-xs font-semibold mb-2">Reset your password</h1>
          {sent ? (
            <div role="status">
              <p className="text-study-400 mt-4">
                If an account exists for <strong className="text-study-700">{email}</strong>, we've sent a link to
                choose a new password. It works once, for an hour.
              </p>
              <p className="text-sm text-study-300 mt-4">
                Nothing arrived? Check your spam folder, or{' '}
                <button type="button" onClick={() => setSent(false)} className="text-seal hover:underline">
                  try again
                </button>
                .
              </p>
            </div>
          ) : (
            <>
              <p className="text-sm text-study-300 mb-6">
                Enter the email you signed up with and we'll send you a reset link.
              </p>
              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label htmlFor="email" className="block text-sm text-study-400 mb-1.5">Email</label>
                  <input
                    id="email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="input-field w-full"
                    placeholder="you@example.com"
                  />
                </div>
                <button type="submit" disabled={loading} className="btn-primary w-full mt-2">
                  {loading ? 'Sending…' : 'Send reset link'}
                </button>
              </form>
            </>
          )}
          <p className="text-sm text-study-300 mt-6">
            <Link to="/login" className="text-seal hover:underline">Back to log in</Link>
          </p>
        </div>
      </div>
    </div>
  )
}
