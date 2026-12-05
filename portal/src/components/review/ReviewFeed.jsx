import React, { useEffect, useMemo, useRef, useState } from 'react'
import { Check, X, FileText, Volume2, VolumeX, PenLine, Columns2 } from 'lucide-react'
import { useJobs, useDeleteJob, useApproveJob, useAutopilot, useRunAutopilot } from '../../hooks/useJobs'
import { jobVideoUrl, jobThumbUrl } from '../../lib/api'
import ABCompare from '../studio/ABCompare'

// Reels that still need a decision: rendered with no upload time, plus versions
// of a script waiting for a winner (one slide per group, the first rendered one).
// Autopilot ones first (they're why you got a notification), then newest first.
export const reviewQueue = (jobs) => {
  const seen = new Set()
  return jobs
    .filter(j => j.status === 'rendered' && (!j.upload_time || j.ab_group))
    .sort((a, b) => (a.variant || '').localeCompare(b.variant || ''))
    .filter(j => {
      if (!j.ab_group) return true
      if (seen.has(j.ab_group)) return false
      seen.add(j.ab_group)
      return true
    })
    .map(j => j.ab_group ? { ...j, versions: jobs.filter(x => x.ab_group === j.ab_group).length } : j)
    .sort((a, b) => (b.needs_review - a.needs_review) || (b.id - a.id))
}

export default function ReviewFeed() {
  const { data: jobs = [], isLoading } = useJobs()
  const list = useMemo(() => reviewQueue(jobs), [jobs])
  const inProgress = jobs.filter(j => j.source === 'autopilot' && ['pending', 'rendering'].includes(j.status)).length

  const [active, setActive] = useState(0)
  const [muted, setMuted] = useState(true)
  const scroller = useRef(null)
  const jumped = useRef(false)

  // Deep link from a notification: /?view=review&job=12 → scroll to that reel
  useEffect(() => {
    if (jumped.current || !list.length) return
    const want = new URLSearchParams(window.location.search).get('job')
    if (!want) { jumped.current = true; return }
    const idx = list.findIndex(j => String(j.id) === want)
    if (idx >= 0) {
      scroller.current?.children[idx]?.scrollIntoView({ block: 'start' })
      setActive(idx)
    }
    jumped.current = true
  }, [list])

  // Track which slide is on screen (drives autoplay + lazy video loading)
  useEffect(() => {
    const root = scroller.current
    if (!root) return
    const obs = new IntersectionObserver((entries) => {
      entries.forEach(e => { if (e.isIntersecting) setActive(Number(e.target.dataset.index)) })
    }, { root, threshold: 0.6 })
    Array.from(root.children).forEach(c => obs.observe(c))
    return () => obs.disconnect()
  }, [list.length])

  if (isLoading) return <Centered>loading…</Centered>
  if (!list.length) return <EmptyState inProgress={inProgress} />

  return (
    <div style={{ position: 'relative', height: '100%', background: '#000' }}>
      <div
        ref={scroller}
        style={{
          height: '100%', overflowY: 'auto', scrollSnapType: 'y mandatory',
          overscrollBehavior: 'contain', scrollbarWidth: 'none',
        }}
      >
        {list.map((job, i) => (
          <ReelSlide
            key={job.id}
            job={job}
            index={i}
            total={list.length}
            isActive={i === active}
            isNear={Math.abs(i - active) <= 1}
            muted={muted}
            onToggleMute={() => setMuted(m => !m)}
          />
        ))}
      </div>
      {inProgress > 0 && (
        <div style={{
          position: 'absolute', top: 'calc(10px + env(safe-area-inset-top))', left: '50%',
          transform: 'translateX(-50%)', fontSize: 11, color: 'var(--text-1)',
          background: 'rgba(0,0,0,0.6)', padding: '4px 10px', borderRadius: 12, pointerEvents: 'none',
        }}>
          {inProgress} more rendering…
        </div>
      )}
    </div>
  )
}

function ReelSlide({ job, index, total, isActive, isNear, muted, onToggleMute }) {
  const video = useRef(null)
  const [sheet, setSheet] = useState(false)
  const [showScript, setShowScript] = useState(false)
  const [armDelete, setArmDelete] = useState(false)
  const [comparing, setComparing] = useState(false)
  const del = useDeleteJob()

  useEffect(() => {
    const v = video.current
    if (!v) return
    if (isActive) v.play().catch(() => {})   // muted autoplay is always allowed
    else v.pause()
  }, [isActive, isNear])

  useEffect(() => {
    if (!armDelete) return
    const t = setTimeout(() => setArmDelete(false), 3000)
    return () => clearTimeout(t)
  }, [armDelete])

  const reject = () => {
    if (!armDelete) { setArmDelete(true); return }
    del.mutate(String(job.id))
  }

  return (
    <section
      data-index={index}
      style={{
        height: '100%', scrollSnapAlign: 'start', scrollSnapStop: 'always',
        position: 'relative', display: 'flex', alignItems: 'center', justifyContent: 'center',
        overflow: 'hidden',
      }}
    >
      {/* 9:16 video, as large as fits */}
      <div style={{ position: 'relative', height: '100%', maxWidth: '100%', aspectRatio: '9 / 16' }}>
        <video
          ref={video}
          src={isNear ? jobVideoUrl(job.id, job.render_meta?.rendered_at) : undefined}
          poster={jobThumbUrl(job.id, job.render_meta?.rendered_at)}
          muted={muted}
          loop
          playsInline
          preload={isNear ? 'auto' : 'none'}
          onClick={onToggleMute}
          style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block', background: '#000' }}
        />

        {/* Top: counter + mute */}
        <div style={{
          position: 'absolute', top: 0, left: 0, right: 0,
          padding: 'calc(12px + env(safe-area-inset-top)) 14px 24px',
          display: 'flex', justifyContent: 'space-between', alignItems: 'center',
          background: 'linear-gradient(rgba(0,0,0,0.55), transparent)', pointerEvents: 'none',
        }}>
          <span style={{ fontSize: 11, color: 'var(--text-1)' }}>{index + 1} / {total}</span>
          <button onClick={onToggleMute} style={{ ...roundBtn(36), pointerEvents: 'auto' }}
                  aria-label={muted ? 'unmute' : 'mute'}>
            {muted ? <VolumeX size={18} /> : <Volume2 size={18} />}
          </button>
        </div>

        {/* Bottom: info */}
        <div style={{
          position: 'absolute', left: 0, right: 72, bottom: 0,
          padding: '40px 14px calc(16px + env(safe-area-inset-bottom))',
          background: 'linear-gradient(transparent, rgba(0,0,0,0.75))',
        }}>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 6 }}>
            {job.ab_group && <Chip color='#00e5a0'>{job.versions} versions</Chip>}
            {job.source === 'autopilot' && <Chip color='#f5a623'>autopilot</Chip>}
            {job.category && job.category !== 'uncategorized' && <Chip>{job.category}</Chip>}
            {job.privacy && <Chip>{job.privacy}</Chip>}
          </div>
          <div style={{ fontSize: 14, fontWeight: 700, color: '#fff', wordBreak: 'break-word' }}>
            {job.reel_name}
          </div>
          {muted && isActive && (
            <div style={{ fontSize: 11, color: 'var(--text-1)', marginTop: 4 }}>tap the video for sound</div>
          )}
        </div>

        {/* Right rail: actions */}
        <div style={{
          position: 'absolute', right: 10, bottom: 'calc(24px + env(safe-area-inset-bottom))',
          display: 'flex', flexDirection: 'column', gap: 18, alignItems: 'center',
        }}>
          {job.ab_group ? (
            <RailButton label='compare' onClick={() => setComparing(true)} bg='var(--accent)' color='#000'>
              <Columns2 size={24} strokeWidth={2.5} />
            </RailButton>
          ) : (
            <RailButton label='approve' onClick={() => setSheet(true)} bg='var(--accent)' color='#000'>
              <Check size={26} strokeWidth={3} />
            </RailButton>
          )}
          <RailButton label={armDelete ? 'sure?' : 'reject'} onClick={reject}
                      bg={armDelete ? '#ff4444' : 'rgba(0,0,0,0.55)'} disabled={del.isPending}>
            <X size={24} strokeWidth={2.5} />
          </RailButton>
          <RailButton label='script' onClick={() => setShowScript(s => !s)} bg='rgba(0,0,0,0.55)'>
            <FileText size={22} />
          </RailButton>
        </div>

        {showScript && (
          <div onClick={() => setShowScript(false)} style={{
            position: 'absolute', inset: 0, background: 'rgba(0,0,0,0.82)',
            padding: 'calc(60px + env(safe-area-inset-top)) 20px 20px', overflowY: 'auto',
          }}>
            <div style={{ fontSize: 10, color: 'var(--text-2)', letterSpacing: '0.1em', marginBottom: 10 }}>
              SCRIPT · tap to close
            </div>
            <pre style={{ whiteSpace: 'pre-wrap', fontFamily: 'var(--font-mono)', fontSize: 15, lineHeight: 1.6, color: '#fff' }}>
              {job.script}
            </pre>
          </div>
        )}
      </div>

      {sheet && <ApproveSheet job={job} onClose={() => setSheet(false)} />}
      {comparing && <ABCompare group={job.ab_group} onClose={() => setComparing(false)} />}
    </section>
  )
}

export function ApproveSheet({ job, onClose }) {
  const approve = useApproveJob()
  const [privacy, setPrivacy] = useState(job.privacy || 'public')
  const [pickTime, setPickTime] = useState(false)
  const [when, setWhen] = useState('')

  const go = (mode, at = '') =>
    approve.mutate({ id: String(job.id), mode, at, privacy }, { onSuccess: onClose })

  return (
    <div onClick={onClose} style={{
      position: 'fixed', inset: 0, zIndex: 50, background: 'rgba(0,0,0,0.55)',
      display: 'flex', alignItems: 'flex-end', justifyContent: 'center',
    }}>
      <div onClick={e => e.stopPropagation()} style={{
        width: '100%', maxWidth: 480, background: 'var(--bg-1)',
        borderTop: '1px solid var(--line-1)', borderRadius: '14px 14px 0 0',
        padding: '16px 16px calc(20px + env(safe-area-inset-bottom))',
        display: 'flex', flexDirection: 'column', gap: 12,
      }}>
        <div style={{ width: 36, height: 4, borderRadius: 2, background: 'var(--line-2)', alignSelf: 'center' }} />
        <div style={{ fontSize: 13, fontWeight: 700 }}>Approve “{job.reel_name}”</div>

        <div style={{ display: 'flex', gap: 6 }}>
          {['public', 'unlisted', 'private'].map(p => (
            <button key={p} onClick={() => setPrivacy(p)} style={{
              flex: 1, padding: '8px 0', borderRadius: 6, fontSize: 12, fontFamily: 'var(--font-mono)',
              background: privacy === p ? 'var(--accent-dim)' : 'transparent',
              color: privacy === p ? 'var(--accent)' : 'var(--text-1)',
              border: `1px solid ${privacy === p ? 'var(--accent)' : 'var(--line-1)'}`,
            }}>{p}</button>
          ))}
        </div>

        <SheetButton primary disabled={approve.isPending} onClick={() => go('next_slot')}
                     title='Next free slot' sub='the next open publishing time' />
        <SheetButton disabled={approve.isPending} onClick={() => go('now')}
                     title='Upload now' sub='goes to YouTube right away' />
        {!pickTime ? (
          <SheetButton disabled={approve.isPending} onClick={() => setPickTime(true)}
                       title='Pick a time…' sub='in your phone’s time zone' />
        ) : (
          <div style={{ display: 'flex', gap: 8 }}>
            <input type='datetime-local' value={when} onChange={e => setWhen(e.target.value)} style={{
              flex: 1, padding: '10px', fontSize: 16, borderRadius: 6, colorScheme: 'dark',
              background: 'var(--bg-2)', color: 'var(--text-0)', border: '1px solid var(--line-1)',
            }} />
            <button disabled={!when || approve.isPending}
                    onClick={() => go('at', new Date(when).toISOString())}
                    style={{
                      padding: '0 16px', borderRadius: 6, border: 'none', fontWeight: 700,
                      background: 'var(--accent)', color: '#000', opacity: when ? 1 : 0.4,
                    }}>set</button>
          </div>
        )}
      </div>
    </div>
  )
}

function EmptyState({ inProgress }) {
  const { data: ap } = useAutopilot()
  const run = useRunAutopilot()
  return (
    <Centered>
      <Check size={36} color='var(--accent)' />
      <div style={{ fontSize: 15, color: 'var(--text-0)', marginTop: 12 }}>all caught up</div>
      <div style={{ fontSize: 12, color: 'var(--text-2)', marginTop: 6, maxWidth: 280 }}>
        {inProgress > 0
          ? `${inProgress} autopilot reel${inProgress > 1 ? 's are' : ' is'} rendering. You'll get a notification when ready.`
          : 'New reels show up here when they finish rendering.'}
      </div>
      {ap?.active && (
        <button onClick={() => run.mutate()} disabled={run.isPending || ap.running} style={{
          marginTop: 20, padding: '10px 16px', borderRadius: 6, display: 'flex', gap: 8, alignItems: 'center',
          background: 'transparent', color: 'var(--accent)', border: '1px solid var(--accent)',
          fontFamily: 'var(--font-mono)', fontSize: 13,
        }}>
          <PenLine size={16} /> {ap.running || run.isPending ? 'writing…' : 'write new reels now'}
        </button>
      )}
    </Centered>
  )
}

// ── small pieces ──────────────────────────────────────────

const roundBtn = (s) => ({
  width: s, height: s, borderRadius: '50%', border: 'none', cursor: 'pointer',
  display: 'flex', alignItems: 'center', justifyContent: 'center',
  background: 'rgba(0,0,0,0.55)', color: '#fff',
})

function RailButton({ children, label, onClick, bg, color = '#fff', disabled }) {
  return (
    <button onClick={onClick} disabled={disabled} style={{
      display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4,
      background: 'none', border: 'none', cursor: 'pointer', color: '#fff', padding: 0,
    }}>
      <span style={{ ...roundBtn(52), background: bg, color }}>{children}</span>
      <span style={{ fontSize: 10, textShadow: '0 1px 2px #000' }}>{label}</span>
    </button>
  )
}

function SheetButton({ title, sub, onClick, primary, disabled }) {
  return (
    <button onClick={onClick} disabled={disabled} style={{
      textAlign: 'left', padding: '12px 14px', borderRadius: 8, cursor: 'pointer',
      background: primary ? 'var(--accent)' : 'var(--bg-2)',
      color: primary ? '#000' : 'var(--text-0)',
      border: primary ? 'none' : '1px solid var(--line-1)',
      fontFamily: 'var(--font-mono)', opacity: disabled ? 0.5 : 1,
    }}>
      <div style={{ fontSize: 14, fontWeight: 700 }}>{title}</div>
      <div style={{ fontSize: 11, opacity: 0.7 }}>{sub}</div>
    </button>
  )
}

function Chip({ children, color }) {
  return (
    <span style={{
      fontSize: 10, padding: '2px 7px', borderRadius: 10,
      background: 'rgba(0,0,0,0.5)', color: color || 'var(--text-1)',
      border: `1px solid ${color ? `${color}66` : 'rgba(255,255,255,0.15)'}`,
    }}>{children}</span>
  )
}

function Centered({ children }) {
  return (
    <div style={{
      height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center',
      justifyContent: 'center', textAlign: 'center', padding: 24, color: 'var(--text-2)', fontSize: 12,
    }}>{children}</div>
  )
}
