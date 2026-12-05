import React, { useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import { ChevronRight, RefreshCw, Settings2, TrendingUp, TrendingDown, Heart } from 'lucide-react'
import { fetchDigestLatest, fetchDigest, runDigest, saveDigestSettings, errorText } from '../../lib/api'

const DAY_NAMES = { mon: 'Monday', tue: 'Tuesday', wed: 'Wednesday', thu: 'Thursday', fri: 'Friday', sat: 'Saturday', sun: 'Sunday' }
const fmt = (n) => (n == null ? '—' : n >= 10000 ? `${(n / 1000).toFixed(1)}k` : n.toLocaleString())
const day = (iso) => new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
const signed = (n) => (n == null ? null : `${n >= 0 ? '+' : ''}${n.toLocaleString()}`)

// Weekly digest: what worked this week and what to do next.
export default function DigestView({ onNavigate }) {
  const qc = useQueryClient()
  const urlId = Number(new URLSearchParams(window.location.search).get('id')) || null
  const [pickedId, setPickedId] = useState(urlId)
  const [building, setBuilding] = useState(false)
  const [editing, setEditing] = useState(false)

  const latest = useQuery({ queryKey: ['digest', 'latest'], queryFn: fetchDigestLatest, staleTime: 60_000 })
  const latestId = latest.data?.digest?.id
  const showId = pickedId && pickedId !== latestId ? pickedId : null
  const past = useQuery({ queryKey: ['digest', showId], queryFn: () => fetchDigest(showId), enabled: !!showId })
  const d = showId ? past.data : latest.data?.digest

  const build = async () => {
    setBuilding(true)
    try {
      await runDigest()
      setPickedId(null)
      await qc.invalidateQueries({ queryKey: ['digest'] })
      toast.success('digest built')
    } catch (e) { toast.error(errorText(e, 'could not build the digest'), { duration: 5000 }) }
    finally { setBuilding(false) }
  }

  const s = latest.data?.settings
  const history = latest.data?.history || []

  return (
    <div style={{ height: '100%', overflowY: 'auto' }}>
      <div style={{
        maxWidth: 760, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 14,
        padding: '16px 16px calc(32px + env(safe-area-inset-bottom))',
      }}>
        <Panel>
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
            <div style={{ flex: 1, minWidth: 0 }}>
              <Title>Weekly digest</Title>
              {d && <Muted>{day(d.period.start)} – {day(d.period.end)} · {d.headline}</Muted>}
            </div>
            <button onClick={build} disabled={building} style={smallBtn} title='build a digest from the latest numbers'>
              <RefreshCw size={12} style={{ animation: building ? 'spin 1s linear infinite' : 'none' }} /> now
            </button>
          </div>
          {s && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <Muted style={{ flex: 1 }}>
                {s.enabled
                  ? `Every ${DAY_NAMES[s.day]} at ${s.time} IST, sent to your phone.`
                  : 'Automatic digest is off.'}
              </Muted>
              <button onClick={() => setEditing(e => !e)} style={smallBtn}><Settings2 size={12} /> schedule</button>
            </div>
          )}
          {editing && s && <ScheduleEditor settings={s} onDone={() => setEditing(false)} />}
          {history.length > 1 && (
            <select value={showId || latestId || ''} onChange={e => setPickedId(Number(e.target.value))} style={select}>
              {history.map((h, i) => (
                <option key={h.id} value={h.id}>{day(h.created_at)}{i === 0 ? ' (latest)' : ''} · {h.headline}</option>
              ))}
            </select>
          )}
        </Panel>

        {latest.isLoading && <Muted>loading…</Muted>}
        {latest.error && <Muted>{errorText(latest.error)}</Muted>}
        {latest.data && !d && !showId && (
          <Panel>
            <Muted>
              No digest yet. {s?.enabled ? `The first one arrives ${DAY_NAMES[s.day]} at ${s.time} IST. ` : ''}
              Tap “now” to build one from the current numbers.
            </Muted>
          </Panel>
        )}
        {d && <Body d={d} onNavigate={onNavigate} />}
      </div>
    </div>
  )
}

function Body({ d, onNavigate }) {
  const w = d.week
  const ch = d.channel
  return (
    <>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 8 }}>
        <Stat k='uploads this week' v={w.uploads} />
        <Stat k='median views' v={fmt(w.median_views)}
              sub={w.change_pct != null ? `${w.change_pct >= 0 ? '+' : ''}${w.change_pct}% vs the 4 weeks before` : null}
              good={w.change_pct != null ? w.change_pct >= 0 : null} />
        <Stat k='subscribers' v={ch?.subscribers != null ? ch.subscribers.toLocaleString() : '—'}
              sub={ch?.subs_delta != null ? `${signed(ch.subs_delta)} since last digest` : null}
              good={ch?.subs_delta != null ? ch.subs_delta >= 0 : null} />
        <Stat k={ch?.views_delta != null ? 'channel views gained' : 'views on this week’s reels'}
              v={fmt(ch?.views_delta ?? w.new_views)} />
      </div>

      {d.actions?.length > 0 && (
        <Panel>
          <Title>Do next</Title>
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            {d.actions.map((a, i) => (
              <button key={i} onClick={() => onNavigate?.(a.view)} style={{
                display: 'flex', alignItems: 'center', gap: 10, textAlign: 'left', padding: '11px 0',
                background: 'none', border: 'none', borderTop: i ? '1px solid var(--line-0)' : 'none',
                color: 'var(--text-0)', fontFamily: 'var(--font-mono)', fontSize: 13, lineHeight: 1.45, cursor: 'pointer',
              }}>
                <span style={{ color: 'var(--accent)', fontWeight: 700, width: 16, flexShrink: 0 }}>{i + 1}</span>
                <span style={{ flex: 1 }}>{a.text}</span>
                <ChevronRight size={16} style={{ color: 'var(--text-2)', flexShrink: 0 }} />
              </button>
            ))}
          </div>
        </Panel>
      )}

      {d.top?.length > 0 && (
        <Panel>
          <Title><TrendingUp size={14} style={{ color: 'var(--accent)' }} /> Best this week</Title>
          {d.top.map(r => <ReelRow key={r.video_id} r={r} />)}
        </Panel>
      )}
      {d.bottom?.length > 0 && (
        <Panel>
          <Title><TrendingDown size={14} style={{ color: '#ff8866' }} /> Weakest this week</Title>
          <Muted>Reels at least 2 days old. Notice what their hooks have in common.</Muted>
          {d.bottom.map(r => <ReelRow key={r.video_id} r={r} />)}
        </Panel>
      )}
      {d.loved?.length > 0 && (
        <Panel>
          <Title><Heart size={14} style={{ color: '#ff6699' }} /> Most liked per view</Title>
          {d.loved.map(r => <ReelRow key={r.video_id} r={r} />)}
        </Panel>
      )}

      {d.best_hours?.length > 0 && (
        <Panel>
          <Title>Best upload hours</Title>
          <Muted>Median views by the hour reels went live. Your slots: {d.slots_local.join(', ')} IST.</Muted>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {d.best_hours.map((h, i) => (
              <span key={h.hour_utc} style={{
                ...chip, borderColor: i === 0 ? 'var(--accent)' : 'var(--line-2)',
                color: i === 0 ? 'var(--accent)' : 'var(--text-1)',
              }}>
                {h.local} IST · {h.et} ET · {fmt(h.median_views)} ({h.uploads})
              </span>
            ))}
          </div>
        </Panel>
      )}

      <Compare title='Templates' rows={d.templates} note={`last 30 days · fair to compare at 5+ uploads · default: ${d.default_template}`} />
      <Compare title='Topics' rows={d.topics} note='last 30 days' />
      <Compare title='Series' rows={d.series} note='last 30 days' />

      {d.source === 'stored' && (
        <Muted>YouTube couldn’t be reached when this was built, so it uses the view counts saved on each reel.</Muted>
      )}
    </>
  )
}

function ReelRow({ r }) {
  const tags = [r.series, r.template, r.category].filter(Boolean)
  return (
    <a href={`https://youtube.com/shorts/${r.video_id}`} target='_blank' rel='noreferrer' style={{
      display: 'flex', flexDirection: 'column', gap: 4, padding: '9px 0', borderTop: '1px solid var(--line-0)',
      textDecoration: 'none', color: 'var(--text-0)',
    }}>
      <span style={{ fontSize: 13, lineHeight: 1.4 }}>{r.title}</span>
      <span style={{ fontSize: 11, color: 'var(--text-2)', display: 'flex', gap: 10, flexWrap: 'wrap' }}>
        <b style={{ color: 'var(--text-0)' }}>{fmt(r.views)} views</b>
        {r.likes_per_1k != null && <span>{r.likes_per_1k} likes/1k</span>}
        {r.published_at && <span>{day(r.published_at)}</span>}
        {r.young && <span style={{ color: '#e8b04a' }}>still growing</span>}
      </span>
      {tags.length > 0 && <span style={{ fontSize: 11, color: 'var(--text-2)' }}>{tags.join(' · ')}</span>}
    </a>
  )
}

function Compare({ title, rows, note }) {
  if (!rows?.length) return null
  const max = Math.max(...rows.map(r => r.median_views || 0), 1)
  return (
    <Panel>
      <Title>{title}</Title>
      <Muted>{note}</Muted>
      {rows.map(r => (
        <div key={r.name} style={{ display: 'flex', flexDirection: 'column', gap: 4, opacity: r.enough ? 1 : 0.6 }}>
          <div style={{ display: 'flex', gap: 8, fontSize: 12, alignItems: 'baseline' }}>
            <span style={{ flex: 1, color: 'var(--text-0)', minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {r.name}
            </span>
            <b style={{ color: 'var(--text-0)' }}>{fmt(r.median_views)}</b>
            <span style={{ color: 'var(--text-2)', fontSize: 11, minWidth: 92, textAlign: 'right' }}>
              {r.uploads} reel{r.uploads === 1 ? '' : 's'}{r.likes_per_1k != null ? ` · ${r.likes_per_1k}/1k` : ''}
            </span>
          </div>
          <div style={{ height: 4, background: 'var(--bg-3)', borderRadius: 2 }}>
            <div style={{ width: `${(100 * (r.median_views || 0)) / max}%`, height: '100%', borderRadius: 2,
                          background: r.enough ? 'var(--accent)' : 'var(--text-2)' }} />
          </div>
        </div>
      ))}
    </Panel>
  )
}

function ScheduleEditor({ settings, onDone }) {
  const qc = useQueryClient()
  const [v, setV] = useState(settings)
  const [saving, setSaving] = useState(false)
  useEffect(() => setV(settings), [settings])
  const save = async () => {
    setSaving(true)
    try {
      await saveDigestSettings(v)
      await qc.invalidateQueries({ queryKey: ['digest', 'latest'] })
      toast.success('schedule saved')
      onDone()
    } catch (e) { toast.error(errorText(e, 'could not save'), { duration: 5000 }) }
    finally { setSaving(false) }
  }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, padding: 12, borderRadius: 8, background: 'var(--bg-0)' }}>
      <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, color: 'var(--text-0)' }}>
        <input type='checkbox' checked={v.enabled} onChange={e => setV({ ...v, enabled: e.target.checked })}
               style={{ accentColor: 'var(--accent)', width: 18, height: 18 }} />
        send a digest every week
      </label>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', opacity: v.enabled ? 1 : 0.5 }}>
        <select value={v.day} onChange={e => setV({ ...v, day: e.target.value })} style={{ ...select, flex: 1, minWidth: 140 }}>
          {Object.entries(DAY_NAMES).map(([k, n]) => <option key={k} value={k}>{n}</option>)}
        </select>
        <input type='time' value={v.time} onChange={e => setV({ ...v, time: e.target.value })}
               style={{ ...select, width: 120 }} />
        <span style={{ alignSelf: 'center', fontSize: 11, color: 'var(--text-2)' }}>IST</span>
      </div>
      <div style={{ display: 'flex', gap: 8 }}>
        <button onClick={save} disabled={saving} style={primaryBtn}>{saving ? 'saving…' : 'save'}</button>
        <button onClick={onDone} style={smallBtn}>cancel</button>
      </div>
    </div>
  )
}

function Stat({ k, v, sub, good }) {
  return (
    <div style={{ border: '1px solid var(--line-1)', borderRadius: 8, padding: '10px 12px', background: 'var(--bg-1)' }}>
      <div style={{ fontSize: 10, color: 'var(--text-2)', letterSpacing: '0.04em' }}>{k}</div>
      <div style={{ fontSize: 20, fontWeight: 700, color: 'var(--text-0)', marginTop: 4 }}>{v}</div>
      {sub && (
        <div style={{ fontSize: 11, marginTop: 3, color: good == null ? 'var(--text-2)' : good ? 'var(--accent)' : '#ff8866' }}>
          {sub}
        </div>
      )}
    </div>
  )
}

function Panel({ children }) {
  return (
    <section style={{
      border: '1px solid var(--line-1)', borderRadius: 10, background: 'var(--bg-1)',
      padding: 14, display: 'flex', flexDirection: 'column', gap: 10,
    }}>{children}</section>
  )
}
const Title = ({ children }) => (
  <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-0)', display: 'flex', alignItems: 'center', gap: 6 }}>
    {children}
  </div>
)
const Muted = ({ children, style }) => (
  <div style={{ fontSize: 12, color: 'var(--text-2)', lineHeight: 1.5, ...style }}>{children}</div>
)
const smallBtn = {
  display: 'inline-flex', alignItems: 'center', gap: 5, padding: '6px 10px', borderRadius: 4, fontSize: 11,
  fontFamily: 'var(--font-mono)', cursor: 'pointer', background: 'transparent', border: '1px solid var(--line-2)',
  color: 'var(--text-1)', flexShrink: 0,
}
const primaryBtn = {
  padding: '8px 18px', borderRadius: 6, border: 'none', fontFamily: 'var(--font-mono)', fontSize: 13, fontWeight: 700,
  background: 'var(--accent)', color: '#000', cursor: 'pointer',
}
const select = {
  background: 'var(--bg-0)', color: 'var(--text-0)', border: '1px solid var(--line-1)', borderRadius: 4,
  padding: '7px 8px', fontFamily: 'var(--font-mono)', fontSize: 12, width: '100%',
}
const chip = {
  fontSize: 11, padding: '5px 9px', borderRadius: 4, border: '1px solid var(--line-2)', fontFamily: 'var(--font-mono)',
}
