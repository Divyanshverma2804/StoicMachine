import React, { useState } from 'react'
import { login } from '../../lib/api'

export default function Login({ onLoggedIn }) {
  const [user, setUser] = useState('admin')
  const [pw, setPw] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setErr('')
    try {
      await login(user, pw)
      onLoggedIn()
    } catch (ex) {
      setErr(ex?.response?.status === 429 ? 'too many attempts, wait a minute'
        : ex?.response?.data?.detail || 'login failed')
    } finally {
      setBusy(false)
    }
  }

  const field = {
    width: '100%', padding: '12px 14px', fontSize: 16,   // 16px stops iOS zooming in
    background: 'var(--bg-1)', color: 'var(--text-0)',
    border: '1px solid var(--line-1)', borderRadius: 6,
    fontFamily: 'var(--font-mono)', outline: 'none',
  }

  return (
    <div style={{
      minHeight: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center',
      padding: 24, paddingTop: 'max(24px, env(safe-area-inset-top))',
    }}>
      <form onSubmit={submit} style={{ width: '100%', maxWidth: 340, display: 'flex', flexDirection: 'column', gap: 12 }}>
        <img src='/icons/icon-192.png?v=2' alt='' width={56} height={56} style={{ borderRadius: 12, marginBottom: 4 }} />
        <div style={{ fontSize: 18, fontWeight: 700, letterSpacing: '0.12em', textTransform: 'uppercase' }}>
          reel<span style={{ color: 'var(--accent)' }}>forge</span>
        </div>
        <div style={{ fontSize: 12, color: 'var(--text-2)', marginBottom: 8 }}>
          sign in once, this device stays logged in
        </div>
        <input style={field} value={user} onChange={e => setUser(e.target.value)}
               autoComplete='username' autoCapitalize='none' placeholder='username' />
        <input style={field} value={pw} onChange={e => setPw(e.target.value)} type='password'
               autoComplete='current-password' placeholder='password' autoFocus />
        {err && <div style={{ color: '#ff6666', fontSize: 12 }}>{err}</div>}
        <button type='submit' disabled={busy || !pw} style={{
          padding: '12px 14px', fontSize: 14, fontWeight: 700, borderRadius: 6,
          background: 'var(--accent)', color: '#000', border: 'none',
          fontFamily: 'var(--font-mono)', cursor: 'pointer', opacity: busy || !pw ? 0.5 : 1,
        }}>
          {busy ? 'signing in…' : 'sign in'}
        </button>
      </form>
    </div>
  )
}
