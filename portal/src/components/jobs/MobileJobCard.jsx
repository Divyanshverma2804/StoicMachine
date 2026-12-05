import React, { useState } from 'react'
import toast from 'react-hot-toast'
import {
  MoreHorizontal, Play, FileText, RotateCcw, Copy, Globe, Trash2, RefreshCw, ExternalLink, Check, Columns2, X,
} from 'lucide-react'
import Sheet, { SheetItem } from '../ui/Sheet'
import TemplateSelect from '../ui/TemplateSelect'
import { useRetryJob, useDeleteJob, useSetJobPrivacy, useRefreshStats } from '../../hooks/useJobs'
import { useTemplates, useRerender, useAddVariant, useSeries } from '../../hooks/useTemplates'
import { jobVideoUrl, jobThumbUrl } from '../../lib/api'
import { ApproveSheet } from '../review/ReviewFeed'
import ABCompare from '../studio/ABCompare'

const STATUS = {
  pending:   { label: 'queued',    color: '#f5a623' },
  rendering: { label: 'rendering', color: '#8b7bff' },
  rendered:  { label: 'ready',     color: 'var(--accent)' },
  uploading: { label: 'uploading', color: '#4fc3ff' },
  done:      { label: 'live',      color: 'var(--accent)' },
  failed:    { label: 'failed',    color: '#ff5555' },
}

const utc = (iso) => (iso ? new Date(iso.endsWith('Z') ? iso : iso + 'Z') : null)
const when = (d) => d && d.toLocaleString([], { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
const ago = (d) => {
  if (!d) return ''
  const s = (Date.now() - d.getTime()) / 1000
  if (s < 3600) return `${Math.max(1, Math.round(s / 60))}m ago`
  if (s < 86400) return `${Math.round(s / 3600)}h ago`
  return `${Math.round(s / 86400)}d ago`
}
const short = (n) => (n >= 1000 ? `${(n / 1000).toFixed(n >= 10000 ? 0 : 1)}k` : String(n))
const hookOf = (job) => (job.script || '').split('\n')[0]

export default function MobileJobCard({ job }) {
  const [sheet, setSheet] = useState(null)   // menu | approve | rerender | version | script | video | compare
  const close = () => setSheet(null)
  const { data: tplData } = useTemplates()
  const { data: seriesData } = useSeries()
  const retry = useRetryJob()
  const del = useDeleteJob()
  const setPrivacy = useSetJobPrivacy()
  const stats = useRefreshStats()

  const id = String(job.id)
  const st = STATUS[job.status] || { label: job.status, color: 'var(--text-2)' }
  const meta = job.render_meta || {}
  const series = seriesData?.series?.find(s => s.id === job.series_id)
  const tplName = meta.template_name
    || tplData?.templates?.find(t => t.id === (job.template_id || tplData?.default_id))?.name
  const hasVideo = !!job.output_path && ['rendered', 'failed', 'done'].includes(job.status)
  const scheduled = utc(job.upload_time)
  const busy = ['pending', 'rendering', 'uploading'].includes(job.status)

  let primary = null
  if (job.status === 'rendered' && job.ab_group) {
    primary = <Primary onClick={() => setSheet('compare')} icon={<Columns2 size={16} />}>compare versions</Primary>
  } else if (job.status === 'rendered' && !scheduled) {
    primary = <Primary onClick={() => setSheet('approve')} icon={<Check size={16} />}>approve</Primary>
  } else if (job.status === 'rendered') {
    primary = <Primary ghost onClick={() => setSheet('approve')}>goes live {when(scheduled)}</Primary>
  } else if (job.status === 'failed') {
    primary = <Primary warn onClick={() => retry.mutate(id)} icon={<RotateCcw size={15} />}>retry</Primary>
  } else if (job.status === 'done' && job.yt_video_id) {
    primary = (
      <a href={`https://youtube.com/shorts/${job.yt_video_id}`} target='_blank' rel='noreferrer' style={{ flex: 1, textDecoration: 'none' }}>
        <Primary ghost icon={<ExternalLink size={15} />}>open on YouTube</Primary>
      </a>
    )
  }

  return (
    <div style={{ padding: '12px 14px', borderBottom: '1px solid var(--line-0)', display: 'flex', gap: 12 }}>
      {/* Thumbnail / status tile */}
      <button onClick={() => hasVideo && setSheet('video')} style={{
        width: 58, height: 103, flexShrink: 0, borderRadius: 6, overflow: 'hidden', padding: 0,
        border: '1px solid var(--line-1)', background: 'var(--bg-2)', position: 'relative', cursor: hasVideo ? 'pointer' : 'default',
      }}>
        {hasVideo
          ? <img src={jobThumbUrl(job.id, meta.rendered_at)} alt='' loading='lazy'
                 style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }} />
          : <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <span style={{ width: 8, height: 8, borderRadius: '50%', background: st.color,
                             animation: busy ? 'pulse-dot 1.5s infinite' : 'none' }} />
            </div>}
        {hasVideo && (
          <span style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <Play size={18} color='#fff' fill='rgba(255,255,255,0.85)' />
          </span>
        )}
      </button>

      <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 5 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <span style={{ fontSize: 10, fontWeight: 700, color: st.color, letterSpacing: '0.06em', textTransform: 'uppercase' }}>
            {st.label}
          </span>
          {job.needs_review && <span style={{ fontSize: 10, color: '#f5a623' }}>· autopilot</span>}
          <span style={{ marginLeft: 'auto', fontSize: 10, color: 'var(--text-3)' }}>{ago(utc(job.created_at))}</span>
        </div>
        <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-0)', lineHeight: 1.35,
                      display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
          {hookOf(job) || job.reel_name}
        </div>
        <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
          {series && <Tag accent>{series.name}{job.series_no ? ` No. ${job.series_no}` : ''}</Tag>}
          {job.variant && <Tag accent>version {job.variant}</Tag>}
          {tplName && <Tag>{tplName}</Tag>}
          {job.category && job.category !== 'uncategorized' && <Tag>{job.category.replace(/_/g, ' ')}</Tag>}
          {job.privacy && job.privacy !== 'public' && <Tag>{job.privacy}</Tag>}
        </div>
        {job.status === 'done' && (
          <div style={{ fontSize: 11, color: 'var(--text-1)' }}>
            {short(job.views || 0)} views
            {job.likes != null && ` · ${short(job.likes)} likes`}
            {job.likes != null && job.views > 0 && ` · ${(1000 * job.likes / job.views).toFixed(0)}/1k`}
            {job.comments != null && ` · ${job.comments} comments`}
          </div>
        )}
        {job.error_msg && (
          <div style={{ fontSize: 11, color: '#ff6666', display: '-webkit-box', WebkitLineClamp: 2,
                        WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>{job.error_msg}</div>
        )}
        <div style={{ display: 'flex', gap: 8, marginTop: 2 }}>
          {primary || <div style={{ flex: 1, fontSize: 11, color: 'var(--text-3)', alignSelf: 'center' }}>
            {busy ? (job.status === 'pending' ? 'waiting to render' : `${st.label}…`) : ''}
          </div>}
          <button onClick={() => setSheet('menu')} aria-label='more' style={iconBtn}><MoreHorizontal size={18} /></button>
        </div>
      </div>

      {sheet === 'menu' && (
        <Sheet title={job.reel_name} onClose={close}>
          {hasVideo && <SheetItem icon={<Play size={17} />} label='Watch' onClick={() => setSheet('video')} />}
          <SheetItem icon={<FileText size={17} />} label='Script' onClick={() => setSheet('script')} />
          {['rendered', 'failed'].includes(job.status) && (
            <SheetItem icon={<RotateCcw size={17} />} label='Re-render' sub='same script, any template' onClick={() => setSheet('rerender')} />
          )}
          {!['done', 'uploading'].includes(job.status) && (
            <SheetItem icon={<Copy size={17} />} label='New version (A/B)' sub='render with another template, keep the better one'
                       onClick={() => setSheet('version')} />
          )}
          {job.status === 'done' && job.yt_video_id && (
            <SheetItem icon={<RefreshCw size={17} />} label='Refresh stats' onClick={() => { stats.mutate(id); close() }} />
          )}
          {!['done', 'uploading'].includes(job.status) && (
            <div style={{ borderTop: '1px solid var(--line-0)', padding: '10px 4px', display: 'flex', gap: 6, alignItems: 'center' }}>
              <Globe size={17} color='var(--text-1)' style={{ marginRight: 8 }} />
              {['public', 'unlisted', 'private'].map(p => (
                <button key={p} onClick={() => setPrivacy.mutate({ id, privacy: p })} style={chip((job.privacy || 'public') === p)}>{p}</button>
              ))}
            </div>
          )}
          {!['rendering', 'uploading'].includes(job.status) && (
            <SheetItem icon={<Trash2 size={17} />} danger label={job.status === 'done' ? 'Remove from list' : 'Delete'}
                       sub={job.status === 'done' ? 'stays on YouTube' : null}
                       onClick={() => { if (confirm('Delete this reel?')) { del.mutate(id); close() } }} />
          )}
        </Sheet>
      )}

      {sheet === 'approve' && <ApproveSheet job={job} onClose={close} />}
      {sheet === 'compare' && <ABCompare group={job.ab_group} onClose={close} />}
      {sheet === 'rerender' && <TemplateSheet job={job} mode='rerender' onClose={close} />}
      {sheet === 'version' && <TemplateSheet job={job} mode='version' onClose={close} />}

      {sheet === 'script' && (
        <Sheet title='Script' onClose={close}>
          <pre style={{ whiteSpace: 'pre-wrap', fontFamily: 'var(--font-mono)', fontSize: 14, lineHeight: 1.6,
                        color: 'var(--text-0)', margin: 0 }}>{job.script}</pre>
          <button onClick={() => { navigator.clipboard.writeText(job.script); toast.success('copied') }} style={chip(false)}>copy</button>
        </Sheet>
      )}

      {sheet === 'video' && (
        <div onClick={close} style={{ position: 'fixed', inset: 0, zIndex: 160, background: '#000',
                                      display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <video src={jobVideoUrl(job.id, meta.rendered_at)} autoPlay controls playsInline loop
                 onClick={e => e.stopPropagation()} style={{ maxWidth: '100%', maxHeight: '100%' }} />
          <button onClick={close} aria-label='close' style={{
            position: 'absolute', top: 'calc(12px + env(safe-area-inset-top))', right: 12, ...iconBtn,
            background: 'rgba(0,0,0,0.6)', color: '#fff',
          }}><X size={20} /></button>
        </div>
      )}
    </div>
  )
}

function TemplateSheet({ job, mode, onClose }) {
  const rerender = useRerender()
  const addVariant = useAddVariant()
  const { data } = useTemplates()
  const [tpl, setTpl] = useState(mode === 'rerender' && job.template_id && job.template_id !== data?.default_id ? job.template_id : '')
  const [freshVoice, setFreshVoice] = useState(false)
  const [freshBg, setFreshBg] = useState(false)
  const pending = rerender.isPending || addVariant.isPending

  const go = () => {
    if (mode === 'rerender') {
      rerender.mutate({ id: String(job.id), template_id: tpl || null, fresh_voice: freshVoice, fresh_background: freshBg },
                      { onSuccess: onClose })
    } else {
      addVariant.mutate({ id: String(job.id), template_id: tpl || null }, { onSuccess: onClose })
    }
  }
  return (
    <Sheet title={mode === 'rerender' ? 'Re-render' : 'New version'} onClose={onClose}>
      <div style={{ fontSize: 12, color: 'var(--text-2)' }}>template</div>
      <TemplateSelect value={tpl} onChange={setTpl} style={{ width: '100%', padding: '10px', fontSize: 14 }} />
      {mode === 'rerender' ? (
        <>
          <Check2 checked={freshVoice} onChange={setFreshVoice} label='new voice take' sub='slower; otherwise the voice is reused when it can be' />
          <Check2 checked={freshBg} onChange={setFreshBg} label='new background images' />
        </>
      ) : (
        <div style={{ fontSize: 12, color: 'var(--text-2)', lineHeight: 1.5 }}>
          Same script, this template. Neither version uploads until you compare them and keep one.
        </div>
      )}
      <Primary onClick={go} disabled={pending}>{pending ? 'queueing…' : mode === 'rerender' ? 'render again' : 'queue version'}</Primary>
    </Sheet>
  )
}

function Check2({ checked, onChange, label, sub }) {
  return (
    <label style={{ display: 'flex', gap: 10, alignItems: 'flex-start', fontSize: 14, color: 'var(--text-0)', padding: '4px 0' }}>
      <input type='checkbox' checked={checked} onChange={e => onChange(e.target.checked)}
             style={{ accentColor: 'var(--accent)', width: 18, height: 18, marginTop: 1 }} />
      <span>{label}{sub && <div style={{ fontSize: 11, color: 'var(--text-2)' }}>{sub}</div>}</span>
    </label>
  )
}

function Primary({ children, onClick, icon, ghost, warn, disabled }) {
  return (
    <button onClick={onClick} disabled={disabled} style={{
      flex: 1, width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
      padding: '9px 12px', borderRadius: 8, fontFamily: 'var(--font-mono)', fontSize: 13, fontWeight: 700,
      cursor: 'pointer', opacity: disabled ? 0.5 : 1,
      background: ghost ? 'transparent' : warn ? 'rgba(245,166,35,0.12)' : 'var(--accent)',
      color: ghost ? 'var(--text-1)' : warn ? '#f5a623' : '#000',
      border: ghost ? '1px solid var(--line-2)' : warn ? '1px solid rgba(245,166,35,0.5)' : 'none',
    }}>{icon}{children}</button>
  )
}

const Tag = ({ children, accent }) => (
  <span style={{
    fontSize: 10, padding: '2px 7px', borderRadius: 10, whiteSpace: 'nowrap',
    color: accent ? 'var(--accent)' : 'var(--text-2)',
    border: `1px solid ${accent ? 'rgba(0,229,160,0.35)' : 'var(--line-1)'}`,
  }}>{children}</span>
)
const iconBtn = {
  width: 38, height: 38, flexShrink: 0, display: 'flex', alignItems: 'center', justifyContent: 'center',
  borderRadius: 8, border: '1px solid var(--line-1)', background: 'transparent', color: 'var(--text-1)', cursor: 'pointer',
}
const chip = (on) => ({
  padding: '6px 12px', borderRadius: 14, fontSize: 12, fontFamily: 'var(--font-mono)', cursor: 'pointer',
  background: on ? 'rgba(0,229,160,0.1)' : 'transparent',
  border: `1px solid ${on ? 'var(--accent)' : 'var(--line-1)'}`, color: on ? 'var(--accent)' : 'var(--text-1)',
})
