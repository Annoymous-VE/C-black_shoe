import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev: `npm run dev` on :5173, API calls proxied to FastAPI on :8000.
// Build: `npm run build` -> dist/, served by FastAPI at http://localhost:8000/ui/
const API = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  base: '/ui/',
  server: {
    port: 5173,
    proxy: Object.fromEntries(
      ['/run', '/trade-groups', '/history', '/leads', '/leads.csv'].map(p => [p, API])
    ),
  },
})
