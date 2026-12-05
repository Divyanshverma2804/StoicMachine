import React, { useEffect, useMemo, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import { RefreshCw } from 'lucide-react'
import { fetchPulse, fetchChannelSettings, saveChannelSettings, previewChannel, errorText } from '../../lib/api'

// Channel page: how the channel is doing, and how every upload presents the brand.
export default function ChannelView() {
  return (
    <div style={{ height: '100%', overflowY: 'auto' }}>
      <div style={{
        maxWidth: 900, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 14,
        padding: '16px 16px calc(32px + env(safe-area-inset-bottom))',
      }}>
        <Pulse />
        <UploadSettings />
      </div>
    </div>
  )
}

// ── Channel pulse ────────────────────────────────────────────────────
const fmtHour = (utcHour, offsetMin) => {
  const m = ((utcHour * 60 + offsetMin) % 1440 + 1440) % 1440
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`
}
const per1k = (v) => (v.likes != null && v.views > 0 ? (1000 * v.likes) / v.views : null)

function Pulse() {
  const qc = useQueryClient()
  const { data, isLoading, error, isFetching } = useQuery({
    queryKey: ['pulse'], queryFn: () => fetchPulse(false), staleTime: 5 * 60_000, retry: false,
  })
  const [sort, setSort] = useState('date')
  const [refreshing, setRefreshing] = useState(false)

  const refresh = async () => {
    setRefreshing(true)
    try { qc.setQueryData(['pulse'], await fetchPulse(true)) }
    catch (e) { toast.error(errorText(e)) }
    finally { setRefreshing(false) }
  }

  const videos = useMemo(() => {
    const v = [...(data?.videos || [])]
    if (sort === 'views') v.sort((a, b) => b.views - a.views)
    else if (sort === 'resonance') v.sort((a, b) => (per1k(b) ?? -1) - (per1k(a) ?? -1))
    else if (sort === 'comments') v.sort((a, b) => (b.comments ?? -1) - (a.comments ?? -1))
    else v.sort((a, b) => b.published_at.localeCompare(a.published_at))
    return v
  }, [data, sort])

  return (
    <Panel>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <Title style={{ flex: 1 }}>Channel pulse {data && `· ${data.channel.title}`}</Title>
        <button onClick={refresh} disabled={refreshing} style={smallBtn} title='fetch fresh numbers from YouTube'>
          <RefreshCw size={12} style={{ animation: refreshing ? 'spin 1s linear infinite' : 'none' }} /> refresh
        </button>
      </div>

      {isLoading && <Muted>reading the channel from YouTube…</Muted>}
      {error && <Muted>{errorText(error)}</Muted>}

      {data && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: 8 }}>
            <Stat k='subscribers' v={data.channel.subscribers?.toLocaleString() ?? 'hidden'} />
            <Stat k='channel views' v={data.channel.views.toLocaleString()} />
            <Stat k='videos' v={data.channel.videos} />
            <Stat k={`median views · last ${data.videos.length}`} v={data.summary.median_views.toLocaleString()} />
            <Stat k='likes per 1k views' v={data.summary.median_likes_per_1k ?? '—'} />
          </div>

          {data.summary.by_hour_utc.length > 0 && (
            <div>
              <Muted style={{ marginBottom: 6 }}>Best upload hours (median views of uploads at that hour)</Muted>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                {data.summary.by_hour_utc.slice(0, 5).map((h, i) => (
                  <span key={h.hour} style={{
                    fontSize: 11, padding: '4px 8px', borderRadius: 4,
                    border: `1px solid ${i === 0 ? 'var(--accent)' : 'var(--line-1)'}`,
                    color: i === 0 ? 'var(--accent)' : 'var(--text-1)',
                  }}>
                    {fmtHour(h.hour, 330)} IST · {fmtHour(h.hour, -300)} ET · {h.median_views.toLocaleString()} ({h.uploads})
                  </span>
                ))}
              </div>
            </div>
          )}

          <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
            <Muted>sort</Muted>
            {[['date', 'newest'], ['views', 'views'], ['resonance', 'likes / 1k'], ['comments', 'comments']].map(([k, l]) => (
              <button key={k} onClick={() => setSort(k)} style={chip(sort === k)}>{l}</button>
            ))}
            <span style={{ marginLeft: 'auto', fontSize: 10, color: 'var(--text-3)' }}>
              {isFetching ? 'updating…' : data.fetched_at && `fetched ${new Date(data.fetched_at).toLocaleTimeString()}`}
            </span>
          </div>

          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
              <thead>
                <tr>{['video', 'published', 'views', 'likes / 1k', 'comments'].map(h => <th key={h} style={th}>{h}</th>)}</tr>
              </thead>
              <tbody>
                {videos.map(v => {
                  const r = per1k(v)
                  return (
                    <tr key={v.id}>
                      <td style={{ ...td, maxWidth: 360 }}>
                        <a href={`https://youtu.be/${v.id}`} target='_blank' rel='noreferrer'
                           style={{ color: 'var(--text-0)', textDecoration: 'none' }}>{v.title}</a>
                        {v.reelforge && (
                          <span style={{ marginLeft: 6, fontSize: 10, color: 'var(--accent)' }}>
                            ◧ {v.reelforge.template || 'reelforge'}
                          </span>
                        )}
                      </td>
                      <td style={{ ...td, whiteSpace: 'nowrap', color: 'var(--text-2)' }}>
                        {new Date(v.published_at).toLocaleDateString(undefined, { day: '2-digit', month: 'short', year: '2-digit' })}
                      </td>
                      <td style={td}>{v.views.toLocaleString()}</td>
                      <td style={{ ...td, color: r != null && r >= 40 ? 'var(--accent)' : 'var(--text-0)' }}>
                        {r != null ? r.toFixed(1) : '—'}
                      </td>
                      <td style={td}>{v.comments ?? '—'}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <Muted>
            Likes per 1,000 views shows how strongly a reel landed with the people who saw it. Write next week's
            scripts in the style of the top ones.
          </Muted>
        </>
      )}
    </Panel>
  )
}

// ── Upload settings ──────────────────────────────────────────────────
function UploadSettings() {
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: ['channelSettings'], queryFn: fetchChannelSettings })
  const [s, setS] = useState(null)
  const [preview, setPreview] = useState(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => { if (data) setS(data.settings) }, [data])

  // Live preview of the next upload with the unsaved settings
  useEffect(() => {
    if (!s) return
    const t = setTimeout(() => {
      previewChannel({ settings: s }).then(setPreview).catch(e => setPreview({ error: errorText(e) }))
    }, 400)
    return () => clearTimeout(t)
  }, [s])

  if (!s) return <Panel><Muted>loading…</Muted></Panel>
  const dirty = JSON.stringify(s) !== JSON.stringify(data.settings)
  const set = (k) => (v) => setS(x => ({ ...x, [k]: v }))

  const save = async () => {
    setSaving(true)
    try {
      const r = await saveChannelSettings(s)
      qc.setQueryData(['channelSettings'], { ...data, settings: r.settings })
      toast.success('saved: used for every upload from now on')
    } catch (e) { toast.error(errorText(e)) } finally { setSaving(false) }
  }

  return (
    <Panel>
      <Title>How uploads present the brand</Title>
      <Muted>Applies to every reel uploaded from now on, autopilot included.</Muted>

      <Row label='title'>
        {[['hook', 'the hook line'], ['name', 'the reel name']].map(([k, l]) => (
          <button key={k} onClick={() => set('title_source')(k)} style={chip(s.title_source === k)}>{l}</button>
        ))}
      </Row>
      <Row label='hashtags in title'>
        {[0, 1, 2, 3, 4, 5].map(n => (
          <button key={n} onClick={() => set('title_hashtags')(n)} style={chip(s.title_hashtags === n)}>{n}</button>
        ))}
      </Row>
      <Row label='brand hashtags'>
        <TagInput value={s.brand_hashtags} onChange={set('brand_hashtags')} placeholder='silenor' />
      </Row>
      <Row label='always add'>
        <TagInput value={s.extra_hashtags} onChange={set('extra_hashtags')} placeholder='discipline, selfimprovement' />
      </Row>
      <Row label='description intro'>
        <textarea value={s.description_intro} onChange={e => set('description_intro')(e.target.value)} rows={2}
                  placeholder='first lines of every description' style={{ ...input, flex: 1, resize: 'vertical' }} />
      </Row>
      <Row label='include script'>
        <label style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 12, color: 'var(--text-1)' }}>
          <input type='checkbox' checked={s.include_script} onChange={e => set('include_script')(e.target.checked)}
                 style={{ accentColor: 'var(--accent)' }} />
          the spoken words help YouTube search understand the reel
        </label>
      </Row>
      <Row label='call to action'>
        <input value={s.cta_line} onChange={e => set('cta_line')(e.target.value)} maxLength={300}
               placeholder='Free: The Silenor Code, 30 rules for a quiet life. silenor.co/code'
               style={{ ...input, flex: 1 }} />
      </Row>
      <Row label='footer'>
        <textarea value={s.description_footer} onChange={e => set('description_footer')(e.target.value)} rows={2}
                  style={{ ...input, flex: 1, resize: 'vertical' }} />
      </Row>
      <Muted>
        Links in Shorts descriptions aren't clickable, so keep the address short and memorable (silenor.co/code),
        and put the clickable link in the channel header in YouTube Studio.
      </Muted>

      {/* Preview */}
      <div style={{ background: 'var(--bg-0)', border: '1px solid var(--line-1)', borderRadius: 6, padding: 12 }}>
        <div style={{ fontSize: 10, color: 'var(--text-2)', letterSpacing: '0.1em', marginBottom: 8 }}>
          PREVIEW {preview?.reel_name && `· ${preview.reel_name}`}
        </div>
        {preview?.error && <Muted>{preview.error}</Muted>}
        {preview?.title && (
          <>
            <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-0)', marginBottom: 8 }}>
              {preview.title} <span style={{ fontSize: 10, color: 'var(--text-3)', fontWeight: 400 }}>{preview.title.length}/100</span>
            </div>
            <pre style={{ whiteSpace: 'pre-wrap', fontFamily: 'var(--font-mono)', fontSize: 11, color: 'var(--text-1)', margin: 0 }}>
              {preview.description}
            </pre>
          </>
        )}
      </div>

      <div style={{ display: 'flex', gap: 8 }}>
        <button onClick={save} disabled={!dirty || saving} style={primaryBtn(!dirty || saving)}>
          {saving ? 'saving…' : dirty ? 'save' : 'saved'}
        </button>
        {dirty && <button onClick={() => setS(data.settings)} style={smallBtn}>discard</button>}
        <button onClick={() => setS(data.defaults)} style={smallBtn}>defaults</button>
      </div>
    </Panel>
  )
}

function TagInput({ value, onChange, placeholder }) {
  const [text, setText] = useState(value.join(', '))
  useEffect(() => { setText(value.join(', ')) }, [value.join(',')]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <input value={text} placeholder={placeholder} onChange={e => setText(e.target.value)}
           onBlur={() => onChange(text.split(/[\s,]+/).map(t => t.replace(/^#/, '').toLowerCase()).filter(Boolean))}
           style={{ ...input, flex: 1 }} />
  )
}

// ── bits ─────────────────────────────────────────────────────────────
const input = {
  background: 'var(--bg-0)', color: 'var(--text-0)', border: '1px solid var(--line-1)', borderRadius: 4,
  padding: '6px 8px', fontFamily: 'var(--font-mono)', fontSize: 12, minWidth: 0,
}
const chip = (on) => ({
  padding: '4px 10px', borderRadius: 14, fontSize: 12, fontFamily: 'var(--font-mono)', cursor: 'pointer',
  background: on ? 'rgba(0,229,160,0.1)' : 'transparent',
  border: `1px solid ${on ? 'var(--accent)' : 'var(--line-1)'}`, color: on ? 'var(--accent)' : 'var(--text-1)',
})
const smallBtn = {
  display: 'inline-flex', alignItems: 'center', gap: 5, padding: '5px 10px', borderRadius: 4, fontSize: 11,
  fontFamily: 'var(--font-mono)', cursor: 'pointer', background: 'transparent', border: '1px solid var(--line-2)',
  color: 'var(--text-1)',
}
const primaryBtn = (off) => ({
  padding: '9px 18px', borderRadius: 6, border: 'none', fontFamily: 'var(--font-mono)', fontSize: 13, fontWeight: 700,
  background: off ? 'var(--bg-3)' : 'var(--accent)', color: off ? 'var(--text-2)' : '#000', cursor: off ? 'default' : 'pointer',
})
const th = { textAlign: 'left', padding: '6px 8px', color: 'var(--text-2)', fontWeight: 400, whiteSpace: 'nowrap' }
const td = { padding: '6px 8px', color: 'var(--text-0)', borderTop: '1px solid var(--line-0)', verticalAlign: 'top' }

function Panel({ children }) {
  return (
    <section style={{
      border: '1px solid var(--line-1)', borderRadius: 10, background: 'var(--bg-1)',
      padding: 14, display: 'flex', flexDirection: 'column', gap: 10,
    }}>{children}</section>
  )
}
const Title = ({ children, style }) => (
  <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-0)', ...style }}>{children}</div>
)
const Muted = ({ children, style }) => (
  <div style={{ fontSize: 11, color: 'var(--text-2)', lineHeight: 1.5, ...style }}>{children}</div>
)
const Stat = ({ k, v }) => (
  <div style={{ background: 'var(--bg-0)', border: '1px solid var(--line-0)', borderRadius: 6, padding: '8px 10px' }}>
    <div style={{ fontSize: 10, color: 'var(--text-2)' }}>{k}</div>
    <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-0)' }}>{v}</div>
  </div>
)
function Row({ label, children }) {
  return (
    <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
      <div style={{ width: 140, fontSize: 12, color: 'var(--text-2)', flexShrink: 0 }}>{label}</div>
      <div style={{ display: 'flex', gap: 6, flex: 1, minWidth: 200, flexWrap: 'wrap', alignItems: 'center' }}>{children}</div>
    </div>
  )
}
