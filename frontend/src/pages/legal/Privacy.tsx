import { Link } from 'react-router-dom'
import LegalPage from './LegalPage'
import { CONTACT_EMAIL, LEGAL_ENTITY } from '@/lib/site'

export default function Privacy() {
  return (
    <LegalPage title="Privacy Policy">
      <p>
        The Scribe is run by {LEGAL_ENTITY} ("we"). This page explains what we collect when you use The Scribe,
        why, who we share it with, and the control you have over it. Questions:{' '}
        <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>.
      </p>

      <h2>What we collect</h2>
      <ul>
        <li><strong>Account details:</strong> your name, email address and a securely hashed password. If you sign in with Google, we receive your name and verified email from Google.</li>
        <li><strong>Your writing and material:</strong> manuscripts, chapters and their saved history, book bible entries, stories and testimonies, uploaded sources (documents, audio and their transcripts), your onboarding answers, your voice profile and companion chat conversations.</li>
        <li><strong>Usage and security records:</strong> a log of AI requests (which feature, which provider, timing and success) used for cost and quality tracking, and rate-limit records that store only one-way hashes of your IP address and email.</li>
      </ul>

      <h2>How we use it</h2>
      <ul>
        <li>To provide the service: storing your work, learning your writing voice, and generating drafts and suggestions you ask for.</li>
        <li>To keep the service safe and affordable: preventing abuse, enforcing usage limits and investigating problems.</li>
        <li>To send you emails you ask for, such as password reset links. We don't send marketing email.</li>
      </ul>
      <p>We don't sell your data, show ads, or use advertising or analytics trackers.</p>

      <h2>Who we share it with</h2>
      <p>We use these service providers to run The Scribe. They process data on our behalf:</p>
      <ul>
        <li><strong>AI model providers</strong> (Groq, Ollama and Anthropic): when you use an AI feature, the relevant text (for example, the chapter, your voice profile and related notes) is sent to one of them to generate a response. Audio you upload is sent to Groq for transcription.</li>
        <li><strong>Hosting and database</strong> (Vercel, Render and Supabase): run the website and API and store your data.</li>
        <li><strong>Email</strong> (Resend): delivers password reset emails.</li>
        <li><strong>Google:</strong> if you use Sign in with Google, and to serve the site's fonts.</li>
      </ul>
      <p>We may also disclose data if the law requires it.</p>

      <h2>Cookies</h2>
      <p>
        We use one strictly necessary cookie to keep you signed in. It is not used for tracking. Google sets its
        own cookies if you use Sign in with Google.
      </p>

      <h2>How long we keep it</h2>
      <ul>
        <li>Your account and writing: until you delete them or your account.</li>
        <li>Rate-limit records and expired sign-in sessions: deleted after 30 days.</li>
        <li>Database backups kept by our hosting provider may hold deleted data for a limited time before they are overwritten.</li>
      </ul>

      <h2>Your choices and rights</h2>
      <ul>
        <li><strong>Download your data</strong> at any time from <Link to="/settings">Settings</Link>.</li>
        <li><strong>Delete your account</strong> and everything in it from <Link to="/settings">Settings</Link>. Deletion is immediate and permanent.</li>
        <li>Depending on where you live, you may also have rights to access, correct, restrict or object to how we use your data, and to complain to your data protection authority. Contact us to use them.</li>
      </ul>

      <h2>Security</h2>
      <p>
        Data travels over HTTPS. Passwords are hashed with bcrypt, and sign-in sessions use secure, HttpOnly
        cookies. No system is perfectly secure, so please use a password you don't use anywhere else.
      </p>

      <h2>Children</h2>
      <p>The Scribe is not intended for children under 16, and we don't knowingly collect their data.</p>

      <h2>Changes</h2>
      <p>If we change this policy in a meaningful way, we'll update the date above and let account holders know.</p>
    </LegalPage>
  )
}
