/**
 * Who runs the site, for the Privacy and Terms pages. Set VITE_LEGAL_ENTITY
 * and VITE_CONTACT_EMAIL in the hosting environment before launch: until
 * then the pages show bracketed placeholders so the gap is obvious.
 */
export const LEGAL_ENTITY = import.meta.env.VITE_LEGAL_ENTITY || '[operator name]'
export const CONTACT_EMAIL = import.meta.env.VITE_CONTACT_EMAIL || '[contact email]'
export const LEGAL_LAST_UPDATED = '1 December 2026'
