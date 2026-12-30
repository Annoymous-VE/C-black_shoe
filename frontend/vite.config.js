import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// Two ways to run the UI:
// 1. Served by the backend (local): `npm run build` -> dist/, opened at http://localhost:8000/ui/
//    Dev: `npm run dev` on :5173/ui/, API calls proxied to the backend on :8000.
// 2. Deployed on its own (e.g. Vercel): set VITE_API_URL to the backend's URL.
//    The app is then served from the site root (/) and calls that backend directly.
const LOCAL_API = 'http://127.0.0.1:8000'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const standalone = Boolean(env.VITE_API_URL)
  return {
    plugins: [react()],
    base: standalone ? '/' : '/ui/',
    server: {
      port: 5173,
      proxy: Object.fromEntries(
        ['/run', '/trade-groups', '/history', '/leads', '/leads.csv'].map(p => [p, LOCAL_API])
      ),
    },
  }
})
