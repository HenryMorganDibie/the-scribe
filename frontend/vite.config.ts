import { defineConfig, loadEnv, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

/**
 * Social preview tags (og:url, og:image) need an absolute URL. It comes from
 * VITE_SITE_URL at build time, so moving to a new domain is an env change in
 * Vercel, not a code edit.
 */
function siteUrl(url: string): Plugin {
  return {
    name: 'site-url',
    transformIndexHtml: (html) => html.replace(/__SITE_URL__/g, url),
  }
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const url = (env.VITE_SITE_URL || 'https://the-scribe-ebon.vercel.app').replace(/\/$/, '')
  return {
    plugins: [react(), siteUrl(url)],
    resolve: {
      alias: { '@': path.resolve(__dirname, './src') },
    },
    server: { port: 5173 },
  }
})
