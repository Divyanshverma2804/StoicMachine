// Web Push + PWA helpers. Push needs a secure context (HTTPS or localhost) and,
// on iPhone, the app must be installed to the Home Screen (iOS 16.4+).
import * as api from './api'

export const isStandalone = () =>
  window.matchMedia?.('(display-mode: standalone)').matches || window.navigator.standalone === true

export const isIOS = () =>
  /iphone|ipad|ipod/i.test(navigator.userAgent) ||
  (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)

export const pushSupported = () =>
  window.isSecureContext && 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window

// Why push can't be enabled right now, in plain words (null = it can)
export const pushBlocker = () => {
  if (!window.isSecureContext) return 'Notifications need the portal on HTTPS (see setup guide: Cloudflare Tunnel or Tailscale).'
  if (isIOS() && !isStandalone()) return 'On iPhone: tap Share → "Add to Home Screen", then open ReelForge from the home screen and enable here.'
  if (!pushSupported()) return 'This browser does not support web push.'
  if (Notification.permission === 'denied') return 'Notifications are blocked for this site. Allow them in the browser / phone settings.'
  return null
}

export const registerServiceWorker = async () => {
  if (!('serviceWorker' in navigator) || !window.isSecureContext) return null
  try {
    return await navigator.serviceWorker.register('/sw.js', { scope: '/' })
  } catch (e) {
    console.warn('service worker registration failed', e)
    return null
  }
}

const urlB64ToUint8 = (b64) => {
  const pad = '='.repeat((4 - (b64.length % 4)) % 4)
  const raw = atob((b64 + pad).replace(/-/g, '+').replace(/_/g, '/'))
  return Uint8Array.from([...raw].map((c) => c.charCodeAt(0)))
}

export const currentSubscription = async () => {
  if (!pushSupported()) return null
  const reg = await navigator.serviceWorker.getRegistration('/')
  return reg ? reg.pushManager.getSubscription() : null
}

// Must be called from a tap (browsers require a user gesture for the permission prompt)
export const enablePush = async () => {
  const blocker = pushBlocker()
  if (blocker) throw new Error(blocker)
  const perm = await Notification.requestPermission()
  if (perm !== 'granted') throw new Error('Notification permission was not granted.')
  const reg = (await navigator.serviceWorker.getRegistration('/')) || (await registerServiceWorker())
  await navigator.serviceWorker.ready
  const { publicKey } = await api.fetchPushKey()
  let sub = await reg.pushManager.getSubscription()
  // Server keys changed (e.g. fresh data/ folder) → resubscribe
  if (sub && sub.options?.applicationServerKey) {
    const cur = btoa(String.fromCharCode(...new Uint8Array(sub.options.applicationServerKey)))
      .replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
    if (cur !== publicKey) { await sub.unsubscribe(); sub = null }
  }
  if (!sub) {
    sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlB64ToUint8(publicKey) })
  }
  return api.pushSubscribe(sub.toJSON())
}

export const disablePush = async () => {
  const sub = await currentSubscription()
  if (sub) {
    await api.pushUnsubscribe(sub.endpoint).catch(() => {})
    await sub.unsubscribe()
  }
}

// Home-screen icon badge = reels waiting for review (installed PWAs only)
export const setBadge = (n) => {
  try {
    if (!('setAppBadge' in navigator)) return
    n > 0 ? navigator.setAppBadge(n) : navigator.clearAppBadge()
  } catch { /* unsupported */ }
}
