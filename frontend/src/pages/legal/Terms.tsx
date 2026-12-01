import { Link } from 'react-router-dom'
import LegalPage from './LegalPage'
import { CONTACT_EMAIL, LEGAL_ENTITY } from '@/lib/site'

export default function Terms() {
  return (
    <LegalPage title="Terms of Service">
      <p>
        These terms are an agreement between you and {LEGAL_ENTITY} ("we") for your use of The Scribe. By creating an
        account or using the service, you agree to them. Questions:{' '}
        <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>.
      </p>

      <h2>Your account</h2>
      <ul>
        <li>You must be at least 16 years old to use The Scribe.</li>
        <li>Keep your sign-in details secure. You're responsible for activity on your account.</li>
        <li>Give us an email address you can receive mail at, so you can recover your account.</li>
      </ul>

      <h2>Your writing is yours</h2>
      <p>
        You keep all rights to what you write and upload, and to the drafts The Scribe generates for you, to the
        extent the law allows. You give us only the permission we need to store, process and display your
        content to provide the service to you, including sending it to the AI providers listed in
        our <Link to="/privacy">Privacy Policy</Link>. We don't use your writing to train AI models.
      </p>
      <p>
        You confirm you have the right to upload what you upload. Don't upload material you don't own or have
        permission to use.
      </p>

      <h2>AI-generated content</h2>
      <p>
        The Scribe uses AI to draft and suggest text. AI output can be wrong, incomplete or unintentionally similar
        to existing work. It can misquote or misattribute Scripture and other sources. Review and check everything
        before you publish it. You're responsible for what you publish.
      </p>

      <h2>Acceptable use</h2>
      <p>Don't use The Scribe to:</p>
      <ul>
        <li>break the law or infringe anyone's rights;</li>
        <li>create content that harasses, threatens or sexually exploits anyone;</li>
        <li>attack, overload, scrape or try to get around the security or usage limits of the service;</li>
        <li>resell or share access to your account.</li>
      </ul>
      <p>We may suspend or close accounts that break these rules.</p>

      <h2>Usage limits and changes to the service</h2>
      <p>
        AI features have daily usage limits to keep the service available for everyone. We may change, add or
        remove features, and we'll try to give notice of significant changes.
      </p>

      <h2>Ending your account</h2>
      <p>
        You can delete your account at any time from <Link to="/settings">Settings</Link>, and download your data
        first. If we ever shut The Scribe down, we'll give reasonable notice so you can download your work.
      </p>

      <h2>Disclaimers and liability</h2>
      <p>
        The Scribe is provided "as is", without warranties of any kind. Keep your own copies of important work:
        use Export and Download your data regularly. To the extent the law allows, we aren't liable for indirect
        or consequential losses, or for lost data or content, and our total liability is limited to the amount
        you paid us in the 12 months before the claim. Nothing in these terms limits liability that can't be
        limited by law.
      </p>

      <h2>Changes to these terms</h2>
      <p>
        If we change these terms in a meaningful way, we'll update the date above and let account holders know.
        Continuing to use The Scribe after that means you accept the new terms.
      </p>
    </LegalPage>
  )
}
