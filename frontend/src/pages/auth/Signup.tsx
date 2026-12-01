import { useCallback, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import QuillLogo from '@/components/ui/QuillLogo'
import { useAuthStore } from '@/stores/authStore'
import { detailMessage } from '@/lib/api'
import GoogleSignInButton from '@/components/auth/GoogleSignInButton'
import PasswordInput from '@/components/auth/PasswordInput'

export default function Signup() {
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const { signup, googleLogin } = useAuthStore()
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      await signup(email, password, fullName)
      navigate('/onboarding')
    } catch (err: any) {
      toast.error(detailMessage(err.response?.data?.detail, 'Signup failed'))
    } finally {
      setLoading(false)
    }
  }

  const handleGoogleCredential = useCallback(async (credential: string) => {
    setLoading(true)
    try {
      await googleLogin(credential)
      navigate('/onboarding')
    } catch (err: any) {
      toast.error(detailMessage(err.response?.data?.detail, 'Google sign-in failed'))
    } finally {
      setLoading(false)
    }
  }, [googleLogin, navigate])

  return (
    <div className="min-h-screen bg-paper flex items-center justify-center px-6">
      <div className="w-full max-w-sm">
        <div className="mb-8">
          <Link to="/"><QuillLogo size="lg" /></Link>
        </div>
        <div className="card p-8">
          <h1 className="font-display text-display-xs font-semibold mb-1">Begin your voice interview</h1>
          <p className="text-sm text-study-300 mb-6">About 10 minutes. The Scribe never forgets an answer.</p>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm text-study-400 mb-1.5">Full name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="input-field w-full"
                placeholder="Pastor Jane Doe"
              />
            </div>
            <div>
              <label className="block text-sm text-study-400 mb-1.5">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input-field w-full"
                placeholder="you@example.com"
              />
            </div>
            <div>
              <label htmlFor="password" className="block text-sm text-study-400 mb-1.5">Password</label>
              <PasswordInput
                id="password"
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
            <button type="submit" disabled={loading} className="btn-primary w-full mt-2">
              {loading ? 'Creating account…' : 'Create account'}
            </button>
          </form>
          <div className="flex items-center gap-3 my-6 text-xs text-study-300">
            <div className="h-px bg-rule flex-1" />
            <span>or</span>
            <div className="h-px bg-rule flex-1" />
          </div>
          <GoogleSignInButton onCredential={handleGoogleCredential} onError={toast.error} />
          <p className="text-xs text-study-300 mt-4">
            By creating an account you agree to our{' '}
            <Link to="/terms" className="text-seal hover:underline">Terms</Link> and{' '}
            <Link to="/privacy" className="text-seal hover:underline">Privacy Policy</Link>.
          </p>
          <p className="text-sm text-study-300 mt-6">
            Already have an account?{' '}
            <Link to="/login" className="text-seal hover:underline">Log in</Link>
          </p>
        </div>
      </div>
    </div>
  )
}
