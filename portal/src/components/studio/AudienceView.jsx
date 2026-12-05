import React, { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import { RefreshCw, Sparkles, PenLine, BookOpen, EyeOff, Eye, Heart, MessageCircle, Check } from 'lucide-react'
import {
  fetchAudience, fetchAudienceNow, fetchComments, buildIdeas, setCommentStatus, writeIdea, draftIdea, errorText,
} from '../../lib/api'

const KINDS = [
  { id: 'question',  label: 'questions' },
  { id: 'struggle',  label: 'struggles' },
  { id: 'request',   label: 'requests' },
  { id: 'resonance', label: 'praise' },
  { id: 'other',     label: 'other' },
]
const KIND_COLOR = { question: '#6fb7ff', struggle: '#ff8866', request: '#e8b04a', resonance: 'var(--accent)', other: 'var(--text-2)', spam: '#ff6666' }
const ago = (iso) => {
  if (!iso) return ''
  const h = (Date.now() - new Date(iso).getTime()) / 3.6e6
  return h < 1 ? 'just now' : h < 24 ? `${Math.floor(h)}h ago` : `${Math.floor(h / 24)}d ago`
}

// Audience: what viewers ask and struggle with, turned into reel ideas.
export default function AudienceView({ onNavigate }) {
  const qc = useQueryClient()
  const [kind, setKind] = useState('')
  const [status, setStatus] = useState('new')
  const [busy, setBusy] = useState('')

  const overview = useQuery({ queryKey: ['audience'], queryFn: fetchAudience, staleTime: 60_000 })
  const list = useQuery({
    queryKey: ['audience', 'comments', kind, status],
    queryFn: () => fetchComments({ kind, status }), staleTime: 30_000, keepPreviousData: true,
  })
  const o = overview.data
  const refreshAll = () => qc.invalidateQueries({ queryKey: ['audience'] })

  const run = async (key, fn, ok) => {
    setBusy(key)
    try { const r = await fn(); refreshAll(); if (ok) toast.success(typeof ok === 'function' ? ok(r) : ok) }
    catch (e) { toast.error(errorText(e), { duration: 6000 }) }
    finally { setBusy('') }
  }

  const ideas = o?.ideas?.ideas || []
  const useful = o ? o.counts.question + o.counts.struggle + o.counts.request : 0

  return (
    <div style={{ height: '100%', overflowY: 'auto' }}>
      <div style={{
        maxWidth: 760, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 14,
        padding: '16px 16px calc(32px + env(safe-area-inset-bottom))',
      }}>
        <Panel>
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
            <div style={{ flex: 1 }}>
              <Title>What viewers say</Title>
              <Muted>
                Comments from your most-commented videos, sorted into questions, struggles and requests.
                Each one is a reel waiting to be made. Read every 12 hours.
              </Muted>
            </div>
            <button onClick={() => run('fetch', fetchAudienceNow, r => `${r.added} new comment${r.added === 1 ? '' : 's'} from ${r.videos} videos`)}
                    disabled={!!busy} style={smallBtn}>
              <RefreshCw size={12} style={{ animation: busy === 'fetch' ? 'spin 1s linear infinite' : 'none' }} /> fetch
            </button>
          </div>
          {o?.state?.fetched_at && (
            <Muted>last read {ago(o.state.fetched_at)} · {o.state.videos} videos · {o.total} comments stored</Muted>
          )}
          {o?.state?.errors?.length > 0 && <Muted style={{ color: '#e8b04a' }}>{o.state.errors[0]}</Muted>}
        </Panel>

        {o && (
          <Panel>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Title style={{ flex: 1 }}><Sparkles size={14} style={{ color: 'var(--accent)' }} /> Reel ideas</Title>
              {o.groq && (
                <button onClick={() => run('ideas', buildIdeas, r => `${r.ideas.length} ideas`)} disabled={!!busy || useful < 3}
                        style={smallBtn}>
                  <Sparkles size={12} style={{ animation: busy === 'ideas' ? 'spin 1.5s linear infinite' : 'none' }} />
                  {busy === 'ideas' ? 'thinking…' : ideas.length ? 'new ideas' : 'find ideas'}
                </button>
              )}
            </div>
            {!o.groq && <Muted>Ideas need GROQ_API_KEY on the server. You can still read the comments below.</Muted>}
            {o.groq && !ideas.length && (
              <Muted>
                {useful >= 3
                  ? `Tap “find ideas” to group the ${useful} open questions, struggles and requests into reel ideas.`
                  : 'Ideas appear once there are 3+ open questions, struggles or requests. Fetch comments first.'}
              </Muted>
            )}
            {ideas.map((idea, i) => (
              <IdeaCard key={i} idea={idea} autopilot={o.autopilot} busy={busy}
                        onWrite={() => run(`w${i}`, () => writeIdea(idea),
                                           'autopilot is writing it, it will show up in Review')}
                        onDraft={() => run(`d${i}`, () => draftIdea(idea), 'saved to the Diary')} />
            ))}
            {o.ideas?.built_at && <Muted>built {ago(o.ideas.built_at)}</Muted>}
          </Panel>
        )}

        {o && (
          <Panel>
            <div style={{ display: 'flex', gap: 6, overflowX: 'auto', paddingBottom: 2, margin: '0 -2px', scrollbarWidth: 'none' }}>
              <Pill on={!kind} onClick={() => setKind('')}>all</Pill>
              {KINDS.map(k => (
                <Pill key={k.id} on={kind === k.id} onClick={() => setKind(k.id)} color={KIND_COLOR[k.id]}>
                  {k.label} {status === 'new' && <span style={{ opacity: 0.7 }}>{o.counts[k.id]}</span>}
                </Pill>
              ))}
            </div>
            <div style={{ display: 'flex', gap: 6 }}>
              {['new', 'used', 'hidden'].map(s => (
                <button key={s} onClick={() => setStatus(s)} style={{
                  ...tinyBtn, color: status === s ? 'var(--text-0)' : 'var(--text-2)',
                  borderColor: status === s ? 'var(--line-2)' : 'transparent',
                }}>{s === 'new' ? 'open' : s}</button>
              ))}
            </div>
            {list.isLoading && <Muted>loading…</Muted>}
            {list.data && !list.data.comments.length && (
              <Muted>{o.total ? 'Nothing here.' : 'No comments yet. Tap “fetch” to read them from YouTube.'}</Muted>
            )}
            {list.data?.comments.map(cm => (
              <CommentRow key={cm.id} c={cm} onStatus={(st) => run(`s${cm.id}`, () => setCommentStatus(cm.id, st))} />
            ))}
          </Panel>
        )}
        {overview.error && <Muted>{errorText(overview.error)}</Muted>}
      </div>
    </div>
  )

}

function IdeaCard({ idea, autopilot, busy, onWrite, onDraft }) {
  return (
    <div style={{ borderTop: '1px solid var(--line-0)', paddingTop: 10, display: 'flex', flexDirection: 'column', gap: 6 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        <span style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-0)' }}>{idea.title}</span>
        {idea.pillar && <span style={{ ...chip, color: 'var(--accent)', borderColor: 'var(--accent)' }}>{idea.pillar}</span>}
        <span style={{ fontSize: 11, color: 'var(--text-2)' }}>
          <MessageCircle size={11} style={{ verticalAlign: -1 }} /> {idea.comment_ids?.length || 0}
        </span>
      </div>
      {idea.need && <div style={{ fontSize: 12, color: 'var(--text-1)', lineHeight: 1.5 }}>{idea.need}</div>}
      {idea.hook && (
        <div style={{ fontSize: 13, color: 'var(--text-0)', borderLeft: '2px solid var(--accent)', paddingLeft: 10, lineHeight: 1.45 }}>
          {idea.hook}
        </div>
      )}
      <div style={{ display: 'flex', gap: 8, marginTop: 2 }}>
        {autopilot && (
          <button onClick={onWrite} disabled={!!busy} style={primaryBtn}><PenLine size={13} /> write it</button>
        )}
        <button onClick={onDraft} disabled={!!busy} style={smallBtn}><BookOpen size={12} /> save to Diary</button>
      </div>
    </div>
  )
}

function CommentRow({ c, onStatus }) {
  return (
    <div style={{ borderTop: '1px solid var(--line-0)', paddingTop: 10, display: 'flex', gap: 10 }}>
      <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 5 }}>
        <div style={{ fontSize: 13, color: 'var(--text-0)', lineHeight: 1.5, wordBreak: 'break-word' }}>{c.text}</div>
        <div style={{ fontSize: 11, color: 'var(--text-2)', display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
          <span style={{ color: KIND_COLOR[c.kind] }}>{c.kind === 'resonance' ? 'praise' : c.kind}</span>
          {c.likes > 0 && <span><Heart size={10} style={{ verticalAlign: -1 }} /> {c.likes}</span>}
          <a href={`https://youtube.com/shorts/${c.video_id}`} target='_blank' rel='noreferrer'
             style={{ color: 'var(--text-2)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: 200 }}>
            {c.video_title}
          </a>
          <span>{ago(c.published_at)}</span>
        </div>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        {c.status === 'new' ? (
          <>
            <button onClick={() => onStatus('used')} title='mark as used' aria-label='mark as used' style={iconBtn}><Check size={15} /></button>
            <button onClick={() => onStatus('hidden')} title='hide' aria-label='hide' style={iconBtn}><EyeOff size={15} /></button>
          </>
        ) : (
          <button onClick={() => onStatus('new')} title='back to open' aria-label='back to open' style={iconBtn}><Eye size={15} /></button>
        )}
      </div>
    </div>
  )
}

function Pill({ on, onClick, children, color }) {
  return (
    <button onClick={onClick} style={{
      flexShrink: 0, padding: '6px 12px', borderRadius: 999, fontFamily: 'var(--font-mono)', fontSize: 12, cursor: 'pointer',
      border: `1px solid ${on ? (color || 'var(--accent)') : 'var(--line-1)'}`,
      background: on ? 'var(--bg-3)' : 'transparent', color: on ? (color || 'var(--accent)') : 'var(--text-1)',
    }}>{children}</button>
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
const Title = ({ children, style }) => (
  <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-0)', display: 'flex', alignItems: 'center', gap: 6, ...style }}>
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
const tinyBtn = {
  padding: '3px 8px', borderRadius: 4, fontSize: 11, fontFamily: 'var(--font-mono)', cursor: 'pointer',
  background: 'transparent', border: '1px solid transparent',
}
const primaryBtn = {
  display: 'inline-flex', alignItems: 'center', gap: 6, padding: '7px 14px', borderRadius: 6, border: 'none',
  fontFamily: 'var(--font-mono)', fontSize: 12, fontWeight: 700, background: 'var(--accent)', color: '#000', cursor: 'pointer',
}
const iconBtn = {
  width: 34, height: 34, display: 'flex', alignItems: 'center', justifyContent: 'center', borderRadius: 6,
  background: 'transparent', border: '1px solid var(--line-1)', color: 'var(--text-1)', cursor: 'pointer',
}
const chip = { fontSize: 10, padding: '2px 7px', borderRadius: 4, border: '1px solid var(--line-2)', fontFamily: 'var(--font-mono)' }
