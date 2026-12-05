import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev server proxies API calls to a running backend (override with VITE_BACKEND)
const BACKEND = process.env.VITE_BACKEND || 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/jobs': BACKEND,
      '/submit': BACKEND,
      '/calendar': BACKEND,
      '/diary': BACKEND,
      '/analytics': BACKEND,
      '/auth': BACKEND,
      '/push': BACKEND,
      '/autopilot': BACKEND,
      '/voices': BACKEND,
    }
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  }
})
