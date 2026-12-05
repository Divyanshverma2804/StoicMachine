import React, { useEffect, useRef } from 'react'
import { X, Play, Pause, Trophy } from 'lucide-react'
import { useAbGroup, usePickWinner } from '../../hooks/useTemplates'
import { jobVideoUrl, jobThumbUrl, errorText } from '../../lib/api'

// Full-screen side-by-side view of the versions of one reel. Keep one, the rest are deleted.
export default function ABCompare({ group, onClose }) {
  const { data, isLoading, error } = useAbGroup(group)
  const pick = usePickWinner()
  const videos = useRef({})
  const [playing, setPlaying] = React.useState(false)

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const versions = data?.versions || []
  const busy = versions.some(v => ['pending', 'rendering'].includes(v.status))

  const playAll = () => {
    const vids = Object.values(videos.current).filter(Boolean)
    if (playing) { vids.forEach(v => v.pause()); setPlaying(false); return }
    vids.forEach(v => { v.currentTime = 0; v.play().catch(() => {}) })
    setPlaying(true)
  }

  const keep = (v) => {
    const others = versions.length - 1
    if (!confirm(`Keep version ${v.variant} (${v.template_name}) and delete the other ${others === 1 ? 'one' : others}?`)) return
    pick.mutate({ group, jobId: v.id }, { onSuccess: onClose })
  }

  return (
    <div onClick={onClose} style={{
      position: 'fixed', inset: 0, zIndex: 200, background: 'rgba(0,0,0,0.96)',
      display: 'flex', flexDirection: 'column',
    }}>
      <div onClick={e => e.stopPropagation()} style={{
        display: 'flex', flexDirection: 'column', height: '100%', maxWidth: 1100, width: '100%', margin: '0 auto',
      }}>
        {/* Header */}
        <div style={{
          display: 'flex', alignItems: 'center', gap: 10, flexShrink: 0,
          padding: 'calc(12px + env(safe-area-inset-top)) 16px 12px',
        }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontSize: 10, color: 'var(--text-2)', letterSpacing: '0.1em' }}>COMPARE VERSIONS</div>
            <div style={{ fontSize: 14, fontWeight: 700, color: '#fff', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {versions[0]?.reel_name || '…'}
            </div>
          </div>
          {versions.length > 1 && (
            <button onClick={playAll} style={pill}>
              {playing ? <Pause size={14} /> : <Play size={14} />} {playing ? 'pause' : 'play together'}
            </button>
          )}
          <button onClick={onClose} aria-label='close' style={{ ...pill, padding: 8 }}><X size={18} /></button>
        </div>

        {isLoading && <Msg>loading…</Msg>}
        {error && <Msg>{errorText(error)}</Msg>}

        {/* Versions */}
        <div style={{
          flex: 1, minHeight: 0, display: 'flex', gap: 12, padding: '0 16px', overflowX: 'auto',
          scrollSnapType: 'x mandatory', justifyContent: versions.length <= 2 ? 'center' : 'flex-start',
        }}>
          {versions.map(v => {
            const ready = v.status === 'rendered'
            return (
              <div key={v.id} style={{
                flex: '0 0 auto', height: '100%', display: 'flex', flexDirection: 'column', gap: 8,
                scrollSnapAlign: 'center', width: 'min(80vw, calc((100dvh - 260px) * 9 / 16))', minWidth: 200,
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, color: '#fff' }}>
                  <span style={letter}>{v.variant}</span>
                  <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {v.template_name}
                  </span>
                  {v.render_meta?.voice_reused && <span style={{ fontSize: 10, color: 'var(--text-2)' }}>same voice</span>}
                </div>
                <div style={{
                  flex: 1, minHeight: 0, background: '#000', border: '1px solid var(--line-1)', borderRadius: 6,
                  display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden',
                }}>
                  {ready ? (
                    <video
                      ref={el => { videos.current[v.id] = el }}
                      src={jobVideoUrl(v.id, v.render_meta?.rendered_at)}
                      poster={jobThumbUrl(v.id, v.render_meta?.rendered_at)}
                      controls playsInline loop preload='metadata'
                      onPause={() => setPlaying(false)}
                      style={{ width: '100%', height: '100%', objectFit: 'contain' }}
                    />
                  ) : (
                    <div style={{ fontSize: 12, color: v.status === 'failed' ? '#ff6666' : 'var(--text-2)', padding: 16, textAlign: 'center' }}>
                      {v.status === 'failed' ? `failed: ${v.error_msg || ''}` : `${v.status}…`}
                    </div>
                  )}
                </div>
                <button
                  disabled={!ready || busy || pick.isPending}
                  onClick={() => keep(v)}
                  title={busy ? 'wait until every version has rendered' : ''}
                  style={{
                    padding: '10px 0', borderRadius: 6, border: 'none', fontFamily: 'var(--font-mono)',
                    fontSize: 13, fontWeight: 700, display: 'flex', gap: 6, justifyContent: 'center', alignItems: 'center',
                    background: ready && !busy ? 'var(--accent)' : 'var(--bg-3)',
                    color: ready && !busy ? '#000' : 'var(--text-2)',
                    cursor: ready && !busy ? 'pointer' : 'default',
                  }}>
                  <Trophy size={15} /> keep {v.variant}
                </button>
              </div>
            )
          })}
        </div>

        {/* What differs */}
        {data && (
          <div style={{
            flexShrink: 0, maxHeight: '22vh', overflowY: 'auto', margin: '12px 16px 0',
            padding: '10px 12px calc(10px + env(safe-area-inset-bottom))',
            background: 'var(--bg-1)', border: '1px solid var(--line-1)', borderRadius: 6,
          }}>
            <div style={{ fontSize: 10, color: 'var(--text-2)', letterSpacing: '0.1em', marginBottom: 6 }}>
              WHAT'S DIFFERENT {busy && '· keep is enabled once every version has rendered'}
            </div>
            {data.differences.length === 0 && (
              <div style={{ fontSize: 12, color: 'var(--text-2)' }}>
                Same settings: only the background images differ.
              </div>
            )}
            <table style={{ width: '100%', fontSize: 11, borderCollapse: 'collapse' }}>
              <tbody>
                {data.differences.map(d => (
                  <tr key={d.key} style={{ borderTop: '1px solid var(--line-0)' }}>
                    <td style={{ padding: '4px 8px 4px 0', color: 'var(--text-2)' }}>{d.key}</td>
                    {d.values.map((val, i) => (
                      <td key={i} style={{ padding: '4px 8px', color: 'var(--text-0)', wordBreak: 'break-all' }}>
                        <span style={{ color: 'var(--text-3)' }}>{versions[i]?.variant} </span>{fmt(val)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div style={{ height: 12, flexShrink: 0 }} />
      </div>
    </div>
  )
}

const fmt = (v) => {
  if (Array.isArray(v)) return `${v.length} words`
  if (typeof v === 'boolean') return v ? 'on' : 'off'
  if (v === '' || v == null) return '—'
  return String(v).split('/').pop()
}

const pill = {
  display: 'inline-flex', alignItems: 'center', gap: 6, padding: '6px 12px', borderRadius: 16,
  background: 'rgba(255,255,255,0.08)', border: '1px solid rgba(255,255,255,0.15)', color: '#fff',
  fontFamily: 'var(--font-mono)', fontSize: 12, cursor: 'pointer',
}
const letter = {
  width: 22, height: 22, borderRadius: 4, background: 'var(--accent)', color: '#000',
  fontWeight: 800, display: 'inline-flex', alignItems: 'center', justifyContent: 'center', fontSize: 12,
}
const Msg = ({ children }) => <div style={{ padding: 24, color: 'var(--text-1)', fontSize: 13 }}>{children}</div>
