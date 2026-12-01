import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import QuillLogo from '@/components/ui/QuillLogo'
import { LEGAL_LAST_UPDATED } from '@/lib/site'

export default function LegalPage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="min-h-screen bg-paper">
      <header className="border-b border-paper-300">
        <div className="max-w-3xl mx-auto px-6 py-4">
          <Link to="/"><QuillLogo size="sm" /></Link>
        </div>
      </header>
      <main className="max-w-3xl mx-auto px-6 py-10">
        <h1 className="font-display text-display-md font-semibold mb-2">{title}</h1>
        <p className="text-sm text-study-300 mb-8">Last updated {LEGAL_LAST_UPDATED}</p>
        <div className="space-y-4 text-study-600 leading-relaxed [&_h2]:font-display [&_h2]:text-xl [&_h2]:font-semibold [&_h2]:text-study-700 [&_h2]:pt-4 [&_ul]:list-disc [&_ul]:pl-6 [&_ul]:space-y-1.5 [&_a]:text-seal [&_a:hover]:underline">
          {children}
        </div>
      </main>
      <LegalFooter />
    </div>
  )
}

export function LegalFooter() {
  return (
    <footer className="border-t border-paper-300 py-8">
      <div className="max-w-3xl mx-auto px-6 flex flex-wrap items-center justify-between gap-3 text-sm text-study-300">
        <span>The Scribe · Built to help you finish.</span>
        <nav className="flex gap-4" aria-label="Legal">
          <Link to="/privacy" className="hover:text-seal transition-colors">Privacy</Link>
          <Link to="/terms" className="hover:text-seal transition-colors">Terms</Link>
        </nav>
      </div>
    </footer>
  )
}
