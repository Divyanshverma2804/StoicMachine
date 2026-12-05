import React from 'react'
import ReactDOM from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from './App'
import './styles/global.css'
import { registerServiceWorker } from './lib/push'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // never retry a 401: the app switches to the login screen instead
      retry: (count, err) => err?.response?.status !== 401 && count < 2,
      refetchOnWindowFocus: false,
    },
  },
})

// ── PWA wiring ────────────────────────────────────────────
registerServiceWorker()

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.addEventListener('message', (e) => {
    const msg = e.data || {}
    if (msg.type === 'push') window.dispatchEvent(new Event('rf_push'))
    if (msg.type === 'navigate' && msg.url) {
      window.history.pushState(null, '', msg.url)
      window.dispatchEvent(new Event('rf_navigate'))
    }
  })
}

// Android/desktop Chrome: keep the install prompt for the Settings "install" button
window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault()
  window.__rfInstallPrompt = e
  window.dispatchEvent(new Event('rf_install_available'))
})

ReactDOM.createRoot(document.getElementById('root')).render(
  <QueryClientProvider client={queryClient}>
    <App />
  </QueryClientProvider>
)
