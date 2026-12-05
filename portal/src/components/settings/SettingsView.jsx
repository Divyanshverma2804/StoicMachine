import React, { useEffect, useState } from 'react'
import { Bell, BellOff, Smartphone, PenLine, LogOut, CalendarDays, BookOpen, BarChart3, Download, SlidersHorizontal, Newspaper, MessagesSquare } from 'lucide-react'
import toast from 'react-hot-toast'
import { useAutopilot, useRunAutopilot } from '../../hooks/useJobs'
import { logout, pushTest } from '../../lib/api'
import { enablePush, disablePush, currentSubscription, pushBlocker, isStandalone, isIOS } from '../../lib/push'

export default function SettingsView({ onOpen }) {
  return (
    <div style={{ height: '100%', overflowY: 'auto' }}>
      <div style={{
        maxWidth: 560, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 14,
        padding: '16px 16px calc(24px + env(safe-area-inset-bottom))',
      }}>
        {onOpen && (
          <Card title='Studio'>
            <Row icon={<Newspaper size={18} />} label='Weekly digest' onClick={() => onOpen('digest')} />
            <Row icon={<MessagesSquare size={18} />} label='Audience · what viewers say' onClick={() => onOpen('audience')} />
            <Row icon={<SlidersHorizontal size={18} />} label='Templates' onClick={() => onOpen('templates')} />
            <Row icon={<BarChart3 size={18} />} label='Analytics' onClick={() => onOpen('analytics')} />
            <Row icon={<CalendarDays size={18} />} label='Calendar' onClick={() => onOpen('calendar')} />
            <Row icon={<BookOpen size={18} />} label='Diary' onClick={() => onOpen('diary')} />
          </Card>
        )}
        <AutopilotCard />
        <NotificationsCard />
        <InstallCard />
        <Card title='Account'>
          <Row icon={<LogOut size={18} />} label='Log out of this device' danger onClick={async () => {
            if (!confirm('log out?')) return
            await disablePush().catch(() => {})
            await logout().catch(() => {})
            window.location.href = '/'
          }} />
        </Card>
      </div>
    </div>
  )
}

function NotificationsCard() {
  const [on, setOn] = useState(null)
  const [busy, setBusy] = useState(false)
  const blocker = pushBlocker()

  useEffect(() => { currentSubscription().then(s => setOn(!!s)).catch(() => setOn(false)) }, [])

  const toggle = async () => {
    setBusy(true)
    try {
      if (on) { await disablePush(); setOn(false); toast.success('notifications off on this device') }
      else {
        const r = await enablePush(); setOn(true)
        toast.success(`notifications on · ${r.devices} device${r.devices > 1 ? 's' : ''}`)
      }
    } catch (e) {
      toast.error(e.message || 'could not enable notifications', { duration: 6000 })
    } finally {
      setBusy(false)
    }
  }

  const test = async () => {
    try {
      const r = await pushTest()
      r.delivered ? toast.success(`sent to ${r.delivered} device(s)`) : toast.error('no device accepted it')
    } catch { toast.error('test failed') }
  }

  return (
    <Card title='Notifications'>
      <Text>
        Get a push when an autopilot reel is ready to review, and when a render or upload fails.
        Tapping it opens that reel here.
      </Text>
      {blocker && !on && <Note>{blocker}</Note>}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <Button primary={!on} disabled={busy || on === null || (!!blocker && !on)} onClick={toggle}>
          {on ? <BellOff size={16} /> : <Bell size={16} />}
          {busy ? '…' : on ? 'turn off on this device' : 'enable on this device'}
        </Button>
        {on && <Button onClick={test}>send test</Button>}
      </div>
    </Card>
  )
}

function InstallCard() {
  const [prompt, setPrompt] = useState(() => window.__rfInstallPrompt || null)
  useEffect(() => {
    const h = () => setPrompt(window.__rfInstallPrompt || null)
    window.addEventListener('rf_install_available', h)
    return () => window.removeEventListener('rf_install_available', h)
  }, [])

  if (isStandalone()) {
    return (
      <Card title='App'>
        <Text><Smartphone size={14} style={{ verticalAlign: -2 }} /> Running as an installed app.</Text>
      </Card>
    )
  }
  return (
    <Card title='Install the app'>
      {prompt ? (
        <Button primary onClick={async () => { prompt.prompt(); await prompt.userChoice; window.__rfInstallPrompt = null; setPrompt(null) }}>
          <Download size={16} /> install ReelForge
        </Button>
      ) : isIOS() ? (
        <Text>In Safari tap <b>Share</b> → <b>Add to Home Screen</b>. Then open ReelForge from the home screen
          to enable notifications (iPhone only allows push for installed apps).</Text>
      ) : (
        <Text>Use your browser menu → <b>Install app</b> / <b>Add to Home screen</b>.</Text>
      )}
    </Card>
  )
}

function AutopilotCard() {
  const { data: ap } = useAutopilot()
  const run = useRunAutopilot()
  if (!ap) return null
  return (
    <Card title='Autopilot'>
      {!ap.configured ? (
        <Note>Off: add GROQ_API_KEY to the server's .env and restart.</Note>
      ) : (
        <>
          <Stat k='status' v={!ap.enabled ? 'off' : ap.running ? 'writing…' : 'on'} />
          <Stat k='awaiting review' v={`${ap.awaiting_review} / ${ap.max_awaiting}`} />
          <Stat k='written last 24h' v={`${ap.created_last_24h} / ${ap.daily_limit}`} />
          <Stat k='runs when idle for' v={`${ap.lookahead_hours}h · checks every ${ap.interval_minutes}m`} />
          <Stat k='model' v={ap.model} />
          {ap.last_error && <Note>last error: {ap.last_error}</Note>}
          {ap.active && (
            <Button onClick={() => run.mutate()} disabled={run.isPending || ap.running}>
              <PenLine size={16} /> {ap.running || run.isPending ? 'writing…' : 'write new reels now'}
            </Button>
          )}
        </>
      )}
    </Card>
  )
}

// ── small pieces ──────────────────────────────────────────

function Card({ title, children }) {
  return (
    <section style={{
      border: '1px solid var(--line-1)', borderRadius: 10, background: 'var(--bg-1)',
      padding: 14, display: 'flex', flexDirection: 'column', gap: 10,
    }}>
      <div style={{ fontSize: 10, color: 'var(--text-2)', letterSpacing: '0.1em', textTransform: 'uppercase' }}>{title}</div>
      {children}
    </section>
  )
}

const Text = ({ children }) => <div style={{ fontSize: 13, color: 'var(--text-1)', lineHeight: 1.6 }}>{children}</div>

const Note = ({ children }) => (
  <div style={{
    fontSize: 12, color: '#f5a623', background: 'rgba(245,166,35,0.08)',
    border: '1px solid rgba(245,166,35,0.25)', borderRadius: 6, padding: '8px 10px', lineHeight: 1.5,
  }}>{children}</div>
)

const Stat = ({ k, v }) => (
  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, fontSize: 12 }}>
    <span style={{ color: 'var(--text-2)' }}>{k}</span>
    <span style={{ color: 'var(--text-0)', textAlign: 'right', wordBreak: 'break-all' }}>{v}</span>
  </div>
)

function Button({ children, onClick, primary, disabled }) {
  return (
    <button onClick={onClick} disabled={disabled} style={{
      display: 'inline-flex', alignItems: 'center', gap: 8, padding: '10px 14px', borderRadius: 6,
      fontSize: 13, fontFamily: 'var(--font-mono)', cursor: 'pointer',
      background: primary ? 'var(--accent)' : 'transparent',
      color: primary ? '#000' : 'var(--text-0)',
      border: primary ? 'none' : '1px solid var(--line-2)',
      fontWeight: primary ? 700 : 400, opacity: disabled ? 0.45 : 1,
    }}>{children}</button>
  )
}

function Row({ icon, label, onClick, danger }) {
  return (
    <button onClick={onClick} style={{
      display: 'flex', alignItems: 'center', gap: 12, padding: '10px 2px', width: '100%',
      background: 'none', border: 'none', borderTop: '1px solid var(--line-0)', cursor: 'pointer',
      color: danger ? '#ff6666' : 'var(--text-0)', fontSize: 14, fontFamily: 'var(--font-mono)', textAlign: 'left',
    }}>{icon}{label}</button>
  )
}
