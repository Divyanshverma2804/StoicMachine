import React, { useState, useEffect, useMemo } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Toaster } from 'react-hot-toast'
import { Clapperboard, ListVideo, Plus, Menu, ChevronLeft, TrendingUp } from 'lucide-react'
import Header from './components/layout/Header'
import QueueTab from './components/jobs/QueueTab'
import JobsList from './components/jobs/JobsList'
import SubmitForm from './components/submit/SubmitForm'
import CalendarTab from './components/calendar/CalendarView'
import DiaryTab from './components/diary/DiaryView'
import AnalyticsTab from './components/analytics/AnalyticsView'
import ReviewFeed, { reviewQueue } from './components/review/ReviewFeed'
import SettingsView from './components/settings/SettingsView'
import TemplatesView from './components/studio/TemplatesView'
import ChannelView from './components/studio/ChannelView'
import DigestView from './components/studio/DigestView'
import AudienceView from './components/studio/AudienceView'
import Login from './components/auth/Login'
import { fetchMe } from './lib/api'
import { useJobs } from './hooks/useJobs'
import { setBadge } from './lib/push'

const MOBILE_QUERY = '(max-width: 820px)'
const VIEWS = ['review', 'queue', 'new', 'calendar', 'diary', 'analytics', 'templates', 'channel', 'digest', 'audience', 'settings']

const viewFromUrl = () => {
  const v = new URLSearchParams(window.location.search).get('view')
  return VIEWS.includes(v) ? v : null
}

function useIsMobile() {
  const [m, setM] = useState(() => window.matchMedia(MOBILE_QUERY).matches)
  useEffect(() => {
    const mq = window.matchMedia(MOBILE_QUERY)
    const h = () => setM(mq.matches)
    mq.addEventListener('change', h)
    return () => mq.removeEventListener('change', h)
  }, [])
  return m
}

export default function App() {
  const qc = useQueryClient()
  const [unauthorized, setUnauthorized] = useState(false)
  const me = useQuery({ queryKey: ['me'], queryFn: fetchMe, retry: false, staleTime: Infinity })

  useEffect(() => {
    const h = () => setUnauthorized(true)
    window.addEventListener('rf_unauthorized', h)
    return () => window.removeEventListener('rf_unauthorized', h)
  }, [])

  const toaster = (
    <Toaster
      position='top-center'
      toastOptions={{
        style: {
          background: 'var(--bg-2)', color: 'var(--text-0)', border: '1px solid var(--line-2)',
          borderRadius: 6, fontFamily: 'var(--font-mono)', fontSize: 12, padding: '8px 14px',
        },
        success: { iconTheme: { primary: 'var(--accent)', secondary: 'var(--bg-0)' } },
      }}
    />
  )

  if (me.isLoading) return null
  if (unauthorized || me.isError) {
    return (
      <>
        {toaster}
        <Login onLoggedIn={() => { setUnauthorized(false); qc.invalidateQueries(); me.refetch() }} />
      </>
    )
  }
  return <>{toaster}<Shell /></>
}

function Shell() {
  const qc = useQueryClient()
  const isMobile = useIsMobile()
  const [tab, setTabState] = useState(() => viewFromUrl() || (isMobile ? 'review' : 'queue'))
  const { data: jobs = [] } = useJobs()
  const reviewCount = useMemo(() => reviewQueue(jobs).length, [jobs])

  const setTab = (t) => {
    setTabState(t)
    const url = new URL(window.location.href)
    url.searchParams.set('view', t)
    url.searchParams.delete('job')
    url.searchParams.delete('id')
    window.history.replaceState(null, '', url)
  }

  // Home-screen badge = reels waiting for a decision
  useEffect(() => { setBadge(reviewCount) }, [reviewCount])

  // Service worker messages: a push arrived (refresh), or a notification was tapped (navigate)
  useEffect(() => {
    const onPush = () => { qc.invalidateQueries(['jobs']); qc.invalidateQueries(['autopilot']); qc.invalidateQueries(['digest']) }
    const onNav = () => { const v = viewFromUrl(); if (v) setTabState(v); onPush() }
    window.addEventListener('rf_push', onPush)
    window.addEventListener('rf_navigate', onNav)
    return () => { window.removeEventListener('rf_push', onPush); window.removeEventListener('rf_navigate', onNav) }
  }, [qc])

  const handleOpenInQueue = (content) => {
    sessionStorage.setItem('rf_content', content)
    setTab(isMobile ? 'new' : 'queue')
    setTimeout(() => window.dispatchEvent(new Event('rf_load_content')), 100)
  }

  return isMobile
    ? <MobileShell tab={tab} setTab={setTab} reviewCount={reviewCount} onOpenInQueue={handleOpenInQueue} />
    : <DesktopShell tab={tab === 'new' ? 'queue' : tab} setTab={setTab} reviewCount={reviewCount} onOpenInQueue={handleOpenInQueue} />
}

// ── Desktop: original tabbed layout (+ review & settings tabs) ─────────

function DesktopShell({ tab, setTab, reviewCount, onOpenInQueue }) {
  const pane = (id, el) => (
    <div style={{ display: tab === id ? 'flex' : 'none', flex: 1, overflow: 'hidden' }}>
      <div style={{ flex: 1, overflow: 'hidden' }}>{el}</div>
    </div>
  )
  return (
    <>
      <Header activeTab={tab} onTabChange={setTab} reviewCount={reviewCount} />
      <main style={{ flex: 1, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
        {tab === 'review' && pane('review', <ReviewFeed />)}
        {pane('queue', <QueueTab />)}
        {pane('calendar', <CalendarTab />)}
        {pane('diary', <DiaryTab onOpenInQueue={onOpenInQueue} />)}
        {pane('analytics', <AnalyticsTab />)}
        {tab === 'templates' && pane('templates', <TemplatesView />)}
        {tab === 'channel' && pane('channel', <ChannelView />)}
        {tab === 'digest' && pane('digest', <DigestView onNavigate={setTab} />)}
        {tab === 'audience' && pane('audience', <AudienceView onNavigate={setTab} />)}
        {tab === 'settings' && pane('settings', <SettingsView />)}
      </main>
    </>
  )
}

// ── Mobile / installed PWA: full-screen views + bottom tab bar ─────────

const MOBILE_TABS = [
  { id: 'review',   label: 'Review',   Icon: Clapperboard },
  { id: 'queue',    label: 'Queue',    Icon: ListVideo },
  { id: 'new',      label: 'New',      Icon: Plus },
  { id: 'channel',  label: 'Channel',  Icon: TrendingUp },
  { id: 'settings', label: 'More',     Icon: Menu },
]
const SUB_VIEWS = { digest: 'Weekly digest', audience: 'Audience', calendar: 'Calendar', diary: 'Diary', analytics: 'Analytics', templates: 'Templates' }

function MobileShell({ tab, setTab, reviewCount, onOpenInQueue }) {
  const sub = SUB_VIEWS[tab]
  const activeTab = sub ? 'settings' : tab

  return (
    <div style={{ height: '100dvh', display: 'flex', flexDirection: 'column', background: 'var(--bg-0)' }}>
      {tab !== 'review' && (
        <div style={{
          flexShrink: 0, display: 'flex', alignItems: 'center', gap: 8,
          padding: 'calc(10px + env(safe-area-inset-top)) 14px 10px',
          borderBottom: '1px solid var(--line-0)', fontSize: 13, fontWeight: 700, letterSpacing: '0.06em',
        }}>
          {sub && (
            <button onClick={() => setTab('settings')} aria-label='back'
                    style={{ background: 'none', border: 'none', color: 'var(--text-0)', display: 'flex' }}>
              <ChevronLeft size={20} />
            </button>
          )}
          {!sub && <img src='/icons/logo-64.png?v=2' alt='' width={24} height={24} style={{ borderRadius: 5 }} />}
          {sub || MOBILE_TABS.find(t => t.id === tab)?.label}
        </div>
      )}

      <main style={{ flex: 1, minHeight: 0, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
        {tab === 'review' && <ReviewFeed />}
        {tab === 'queue' && <JobsList compact />}
        {tab === 'new' && <div style={{ flex: 1, overflowY: 'auto' }}><SubmitForm /></div>}
        {tab === 'settings' && <SettingsView onOpen={setTab} />}
        {tab === 'calendar' && <CalendarTab />}
        {tab === 'diary' && <DiaryTab onOpenInQueue={onOpenInQueue} />}
        {tab === 'analytics' && <AnalyticsTab />}
        {tab === 'templates' && <TemplatesView />}
        {tab === 'channel' && <ChannelView />}
        {tab === 'digest' && <DigestView onNavigate={setTab} />}
        {tab === 'audience' && <AudienceView onNavigate={setTab} />}
      </main>

      <nav style={{
        flexShrink: 0, display: 'flex', borderTop: '1px solid var(--line-0)', background: 'var(--bg-0)',
        paddingBottom: 'env(safe-area-inset-bottom)',
      }}>
        {MOBILE_TABS.map(({ id, label, Icon }) => {
          const on = activeTab === id
          return (
            <button key={id} onClick={() => setTab(id)} style={{
              flex: 1, padding: '8px 0 6px', background: 'none', border: 'none', cursor: 'pointer',
              display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 3,
              color: on ? 'var(--accent)' : 'var(--text-2)', fontFamily: 'var(--font-mono)', fontSize: 10,
              position: 'relative',
            }}>
              <Icon size={22} strokeWidth={on ? 2.4 : 1.8} />
              {label}
              {id === 'review' && reviewCount > 0 && (
                <span style={{
                  position: 'absolute', top: 4, left: '50%', marginLeft: 6, minWidth: 16, height: 16,
                  padding: '0 4px', borderRadius: 8, background: 'var(--accent)', color: '#000',
                  fontSize: 10, fontWeight: 700, lineHeight: '16px', textAlign: 'center',
                }}>{reviewCount}</span>
              )}
            </button>
          )
        })}
      </nav>
    </div>
  )
}
