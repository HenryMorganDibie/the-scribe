import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import toast from 'react-hot-toast'
import { Download, Settings as SettingsIcon, Trash2 } from 'lucide-react'
import { api, detailMessage, setCsrfToken } from '@/lib/api'
import { useAuthStore } from '@/stores/authStore'

export default function Settings() {
  const user = useAuthStore((s) => s.user)
  const navigate = useNavigate()
  const [exporting, setExporting] = useState(false)
  const [confirmEmail, setConfirmEmail] = useState('')
  const [deleting, setDeleting] = useState(false)

  const emailMatches = !!user && confirmEmail.trim().toLowerCase() === user.email.toLowerCase()

  const handleExport = async () => {
    setExporting(true)
    try {
      const res = await api.get('/account/export', { responseType: 'blob' })
      const url = URL.createObjectURL(res.data)
      const a = document.createElement('a')
      a.href = url
      a.download = `the-scribe-export-${new Date().toISOString().slice(0, 10)}.json`
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    } catch (err: any) {
      const status = err.response?.status
      toast.error(status === 429 ? 'Export limit reached for today. Please try again tomorrow.' : 'Could not export your data.')
    } finally {
      setExporting(false)
    }
  }

  const handleDelete = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!emailMatches) return
    setDeleting(true)
    try {
      await api.post('/account/delete', { confirm_email: confirmEmail })
      setCsrfToken(null)
      useAuthStore.setState({ user: null, loading: false })
      toast.success('Your account and everything in it has been deleted.')
      navigate('/')
    } catch (err: any) {
      toast.error(detailMessage(err.response?.data?.detail, 'Could not delete your account.'))
      setDeleting(false)
    }
  }

  return (
    <div className="px-4 py-6 md:p-8 max-w-3xl mx-auto">
      <div className="flex items-center gap-3 mb-8">
        <SettingsIcon size={24} className="text-seal" />
        <h1 className="font-display text-display-md font-semibold">Settings</h1>
      </div>

      <section className="card p-6 mb-6" aria-labelledby="account-heading">
        <h2 id="account-heading" className="font-display text-xl font-semibold mb-3">Account</h2>
        <dl className="text-sm grid grid-cols-[7rem_1fr] gap-y-2">
          <dt className="text-study-300">Name</dt>
          <dd className="text-study-700">{user?.full_name}</dd>
          <dt className="text-study-300">Email</dt>
          <dd className="text-study-700 break-all">{user?.email}</dd>
        </dl>
        <p className="text-sm text-study-300 mt-4">
          To change your password, log out and use{' '}
          <Link to="/forgot-password" className="text-seal hover:underline">Forgot password</Link>.
          This also works if you signed up with Google and want a password too.
        </p>
      </section>

      <section className="card p-6 mb-6" aria-labelledby="export-heading">
        <h2 id="export-heading" className="font-display text-xl font-semibold mb-2">Download your data</h2>
        <p className="text-sm text-study-400 mb-4">
          One file with everything you've put into The Scribe: manuscripts, chapters and their history, your book
          bible, stories, sources and transcripts, your voice profile and companion chats. To get a manuscript
          as Word or PDF, use Export on the manuscript itself.
        </p>
        <button onClick={handleExport} disabled={exporting} className="btn-secondary flex items-center gap-2">
          <Download size={16} aria-hidden="true" />
          {exporting ? 'Preparing…' : 'Download my data (JSON)'}
        </button>
      </section>

      <section className="card p-6 border-red-300" aria-labelledby="delete-heading">
        <h2 id="delete-heading" className="font-display text-xl font-semibold mb-2 text-red-700">Delete account</h2>
        <p className="text-sm text-study-400 mb-4">
          This permanently deletes your account and every manuscript, chapter, story, source and setting in it.
          It can't be undone. Download your data first if you want a copy.
        </p>
        <form onSubmit={handleDelete} className="space-y-3">
          <label htmlFor="confirm-email" className="block text-sm text-study-400">
            Type your email, <strong className="text-study-700">{user?.email}</strong>, to confirm
          </label>
          <input
            id="confirm-email"
            type="email"
            autoComplete="off"
            value={confirmEmail}
            onChange={(e) => setConfirmEmail(e.target.value)}
            className="input-field w-full max-w-sm"
          />
          <button
            type="submit"
            disabled={!emailMatches || deleting}
            className="flex items-center gap-2 px-4 py-2 rounded text-sm font-medium bg-red-700 text-white hover:bg-red-800 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <Trash2 size={16} aria-hidden="true" />
            {deleting ? 'Deleting…' : 'Delete my account forever'}
          </button>
        </form>
      </section>
    </div>
  )
}
