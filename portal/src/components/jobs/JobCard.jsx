import React, { useState } from 'react'
import StatusBadge from '../ui/StatusBadge'
import Btn from '../ui/Btn'
import DateTimePicker from '../ui/DateTimePicker'
import TemplateSelect from '../ui/TemplateSelect'
import toast from 'react-hot-toast'
import {
  useRetryJob, useDeleteJob, useSetUploadTime,
  useSetJobPrivacy, useUploadNow, useRefreshStats,
} from '../../hooks/useJobs'
import { jobVideoUrl } from '../../lib/api'
import { useTemplates, useRerender, useAddVariant } from '../../hooks/useTemplates'
import ABCompare from '../studio/ABCompare'

const PRIVACY_OPTS = [
  { value: 'public',   label: '🌍 pub'  },
  { value: 'unlisted', label: '🔗 unl'  },
  { value: 'private',  label: '🔒 priv' },
]

export default function JobCard({ job, selected, onToggleSelect }) {
  const [showTimePicker, setShowTimePicker] = useState(false)
  const [pickedTime, setPickedTime] = useState(null)
  const [isHovered, setIsHovered] = useState(false)
  const [showPreview, setShowPreview] = useState(false)
  const [showScript, setShowScript] = useState(false)
  const [showRerender, setShowRerender] = useState(false)
  const [rrTemplate, setRrTemplate] = useState('')
  const [freshVoice, setFreshVoice] = useState(false)
  const [freshBg, setFreshBg] = useState(false)
  const [showVariant, setShowVariant] = useState(false)
  const [varTemplate, setVarTemplate] = useState('')
  const [comparing, setComparing] = useState(false)

  const retryJob     = useRetryJob()
  const deleteJob    = useDeleteJob()
  const setTime      = useSetUploadTime()
  const setPrivacy   = useSetJobPrivacy()
  const uploadNow    = useUploadNow()
  const refreshStats = useRefreshStats()
  const rerender     = useRerender()
  const addVariant   = useAddVariant()
  const { data: tplData } = useTemplates()

  const id = String(job.id)
  const isRendered = job.status === 'rendered'
  const isAuto     = job.source === 'autopilot'
  const canPreview = !!job.output_path && ['rendered', 'failed', 'done'].includes(job.status)
  const canRerender = ['rendered', 'failed'].includes(job.status)
  const canVariant  = ['pending', 'rendering', 'rendered', 'failed'].includes(job.status)
  const isAB        = !!job.ab_group
  const meta = job.render_meta || {}
  const defaultId = tplData?.default_id
  const tplName = tplData?.templates?.find(t => t.id === (job.template_id || defaultId))?.name
    || meta.template_name
  const renderedWith = meta.template_name

  const openRerender = () => {
    setRrTemplate(job.template_id && job.template_id !== defaultId ? job.template_id : '')
    setFreshVoice(false)
    setFreshBg(false)
    setShowRerender(v => !v)
  }

  const submitRerender = () => {
    rerender.mutate(
      { id, template_id: rrTemplate || null, fresh_voice: freshVoice, fresh_background: freshBg },
      { onSuccess: () => { setShowRerender(false); setShowPreview(false) } },
    )
  }

  const handleSetTime = () => {
    if (!pickedTime) return
    setTime.mutate({ id, datetimeLocal: pickedTime.datetimeLocal })
    setShowTimePicker(false)
  }

  const handleCopyName = () => {
    navigator.clipboard.writeText(job.reel_name)
    toast.success('copied to clipboard', { duration: 1500, icon: '📋' })
  }

  return (
    <div
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      style={{
        borderBottom: '1px solid var(--line-0)',
        padding: '16px 20px',
        background: selected ? 'rgba(0,229,160,0.03)' : (isHovered ? 'var(--bg-1)' : 'transparent'),
        borderLeft: selected ? '2px solid var(--accent)' : '2px solid transparent',
        transition: 'all 0.2s cubic-bezier(0.4, 0, 0.2, 1)',
        animation: 'fadeIn 0.2s ease',
        position: 'relative',
      }}
    >
      {/* Top row */}
      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12, marginBottom: 8 }}>
        {isRendered && (
          <input
            type='checkbox'
            checked={selected}
            onChange={() => onToggleSelect(id)}
            style={{ marginTop: 2, accentColor: 'var(--accent)', cursor: 'pointer' }}
          />
        )}
        <div style={{ flex: 1 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <span style={{
              fontSize: 13,
              fontWeight: 600,
              color: 'var(--text-0)',
              letterSpacing: '0.02em',
            }}>
              {job.reel_name}
            </span>
            <button
              onClick={handleCopyName}
              title="Copy Reel Name"
              style={{
                background: 'none',
                border: 'none',
                color: 'var(--text-3)',
                cursor: 'pointer',
                padding: '4px',
                fontSize: 10,
                display: 'flex',
                alignItems: 'center',
                transition: 'color 0.1s',
              }}
              onMouseEnter={(e) => e.target.style.color = 'var(--text-1)'}
              onMouseLeave={(e) => e.target.style.color = 'var(--text-3)'}
            >
              📋
            </button>
            <StatusBadge status={job.status} />
            {isAuto && (
              <span title='written by autopilot (Groq LLM)' style={{
                fontSize: 10,
                color: job.needs_review ? '#f5a623' : 'var(--text-2)',
                border: `1px solid ${job.needs_review ? 'rgba(245,166,35,0.4)' : 'var(--line-1)'}`,
                padding: '1px 6px',
                borderRadius: 2,
              }}>
                {job.needs_review ? 'auto · needs review' : 'auto'}
              </span>
            )}
            {job.category && job.category !== 'uncategorized' && (
              <span style={{
                fontSize: 10,
                color: 'var(--text-2)',
                border: '1px solid var(--line-1)',
                padding: '1px 6px',
                borderRadius: 2,
              }}>
                {job.category}
              </span>
            )}
            {isAB && (
              <span title='one of several versions of this script; keep one in compare' style={{
                fontSize: 10, color: '#000', background: 'var(--accent)', padding: '1px 6px', borderRadius: 2, fontWeight: 700,
              }}>
                version {job.variant}
              </span>
            )}
            {tplName && (
              <span title={renderedWith && renderedWith !== tplName
                      ? `rendered with ${renderedWith}, will use ${tplName} next time`
                      : 'template'} style={{
                fontSize: 10,
                color: 'var(--text-2)',
                border: '1px dashed var(--line-2)',
                padding: '1px 6px',
                borderRadius: 2,
              }}>
                ◧ {renderedWith && renderedWith !== tplName ? `${renderedWith} → ${tplName}` : tplName}
              </span>
            )}
            {job.privacy && (
              <span style={{
                fontSize: 10,
                color: 'var(--text-2)',
                border: '1px solid var(--line-1)',
                padding: '1px 6px',
                borderRadius: 2,
              }}>
                {job.privacy}
              </span>
            )}
          </div>

          {/* Meta row */}
          <div style={{
            display: 'flex',
            gap: 16,
            marginTop: 5,
            fontSize: 11,
            color: 'var(--text-2)',
            flexWrap: 'wrap',
          }}>
            <span>#{id}</span>
            <span>{job.batch_id?.slice(0,8)}…</span>
            <span>{job.created_at}</span>
            {job.upload_time && (
              <span style={{ color: '#f5a623' }}>⏰ {job.upload_time}</span>
            )}
            {job.status === 'done' && job.views != null && (
              <span style={{ color: 'var(--accent)' }}>👁 {Number(job.views).toLocaleString()}</span>
            )}
            {job.yt_video_id && (
              <a
                href={`https://youtu.be/${job.yt_video_id}`}
                target='_blank'
                rel='noreferrer'
                style={{ color: 'var(--accent)', fontSize: 11 }}
              >
                youtu.be/{job.yt_video_id}
              </a>
            )}
          </div>
        </div>
      </div>

      {/* Error */}
      {job.error_msg && (
        <div style={{
          margin: '6px 0',
          padding: '6px 10px',
          background: 'rgba(255,68,68,0.06)',
          border: '1px solid rgba(255,68,68,0.15)',
          borderRadius: 3,
          fontSize: 11,
          color: '#ff6666',
          fontFamily: 'var(--font-mono)',
          wordBreak: 'break-all',
        }}>
          ✗ {job.error_msg}
        </div>
      )}

      {/* Review hint for autopilot reels */}
      {job.needs_review && isRendered && (
        <div style={{ fontSize: 11, color: 'var(--text-2)', margin: '4px 0' }}>
          watch it, then approve with <b>schedule</b> / <b>upload now</b>, or reject with ✕
        </div>
      )}

      {/* Actions */}
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center', marginTop: 6 }}>
        {['failed','pending'].includes(job.status) && (
          <Btn size='sm' variant='warn' onClick={() => retryJob.mutate(id)} disabled={retryJob.isPending}>
            retry
          </Btn>
        )}

        {isAB && (
          <Btn size='sm' variant='success' onClick={() => setComparing(true)}>
            ⇆ compare &amp; keep
          </Btn>
        )}

        {isRendered && !isAB && (
          <>
            <Btn size='sm' onClick={() => setShowTimePicker(v => !v)}>
              {showTimePicker ? 'cancel' : 'schedule'}
            </Btn>
            <Btn size='sm' variant='success' onClick={() => uploadNow.mutate(id)} disabled={uploadNow.isPending}>
              {uploadNow.isPending ? 'uploading…' : '↑ upload now'}
            </Btn>
            {/* Privacy chips */}
            {PRIVACY_OPTS.map(opt => (
              <button
                key={opt.value}
                onClick={() => setPrivacy.mutate({ id, privacy: opt.value })}
                style={{
                  padding: '3px 8px',
                  fontSize: 10,
                  fontFamily: 'var(--font-mono)',
                  background: job.privacy === opt.value ? 'rgba(0,229,160,0.1)' : 'transparent',
                  border: `1px solid ${job.privacy === opt.value ? 'var(--accent)' : 'var(--line-1)'}`,
                  color: job.privacy === opt.value ? 'var(--accent)' : 'var(--text-2)',
                  borderRadius: 2,
                  cursor: 'pointer',
                  transition: 'all 0.1s',
                }}
              >
                {opt.label}
              </button>
            ))}
          </>
        )}

        {canRerender && (
          <Btn size='sm' onClick={openRerender} title='render again, optionally with another template'>
            {showRerender ? 'cancel' : '↻ re-render'}
          </Btn>
        )}

        {canVariant && (
          <Btn size='sm' onClick={() => { setVarTemplate(''); setShowVariant(v => !v) }}
               title='render this script again with another template, then compare'>
            {showVariant ? 'cancel' : '+ version'}
          </Btn>
        )}

        {canPreview && (
          <Btn size='sm' onClick={() => setShowPreview(v => !v)}>
            {showPreview ? 'hide video' : '▶ preview'}
          </Btn>
        )}
        <Btn size='sm' onClick={() => setShowScript(v => !v)}>
          {showScript ? 'hide script' : 'script'}
        </Btn>

        {job.status === 'done' && job.yt_video_id && (
          <Btn size='sm' onClick={() => refreshStats.mutate(id)} disabled={refreshStats.isPending}>
            {refreshStats.isPending ? 'fetching…' : '↻ stats'}
          </Btn>
        )}

        <Btn size='sm' variant='danger' onClick={() => {
          if (confirm(job.needs_review ? 'reject and delete this reel?' : 'delete job?')) deleteJob.mutate(id)
        }}>
          ✕
        </Btn>
      </div>

      {/* Inline video preview (9:16) */}
      {showPreview && canPreview && (
        <div style={{ marginTop: 10 }}>
          <video
            src={jobVideoUrl(id, meta.rendered_at)}
            controls
            playsInline
            preload='metadata'
            style={{
              width: 240,
              maxWidth: '100%',
              aspectRatio: '9 / 16',
              background: '#000',
              border: '1px solid var(--line-1)',
              borderRadius: 3,
              display: 'block',
            }}
          />
        </div>
      )}

      {/* New version panel */}
      {showVariant && canVariant && (
        <div style={{
          marginTop: 10, padding: '10px 12px', background: 'var(--bg-2)',
          border: '1px solid var(--line-1)', borderRadius: 3,
          display: 'flex', flexDirection: 'column', gap: 8, fontSize: 11, color: 'var(--text-1)',
        }}>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <span style={{ color: 'var(--text-2)' }}>new version with</span>
            <TemplateSelect value={varTemplate} onChange={setVarTemplate} />
            <Btn size='sm' variant='success' disabled={addVariant.isPending}
                 onClick={() => addVariant.mutate({ id, template_id: varTemplate || null },
                                                  { onSuccess: () => setShowVariant(false) })}>
              {addVariant.isPending ? 'queueing…' : 'queue it'}
            </Btn>
          </div>
          <div style={{ color: 'var(--text-3)' }}>
            Same script, rendered with this template. It reuses this reel's voice when the voice settings
            match. Neither version uploads until you compare them and keep one.
          </div>
        </div>
      )}

      {comparing && isAB && <ABCompare group={job.ab_group} onClose={() => setComparing(false)} />}

      {/* Re-render panel */}
      {showRerender && canRerender && (
        <div style={{
          marginTop: 10, padding: '10px 12px', background: 'var(--bg-2)',
          border: '1px solid var(--line-1)', borderRadius: 3,
          display: 'flex', flexDirection: 'column', gap: 8, fontSize: 11, color: 'var(--text-1)',
        }}>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <span style={{ color: 'var(--text-2)' }}>template</span>
            <TemplateSelect value={rrTemplate} onChange={setRrTemplate} />
          </div>
          <label style={{ display: 'flex', gap: 6, alignItems: 'center', cursor: 'pointer' }}>
            <input type='checkbox' checked={freshVoice} onChange={e => setFreshVoice(e.target.checked)}
                   style={{ accentColor: 'var(--accent)' }} />
            new voice take <span style={{ color: 'var(--text-3)' }}>(otherwise reused if the script and voice settings didn't change — much faster)</span>
          </label>
          <label style={{ display: 'flex', gap: 6, alignItems: 'center', cursor: 'pointer' }}>
            <input type='checkbox' checked={freshBg} onChange={e => setFreshBg(e.target.checked)}
                   style={{ accentColor: 'var(--accent)' }} />
            new background images
          </label>
          <div>
            <Btn size='sm' variant='success' onClick={submitRerender} disabled={rerender.isPending}>
              {rerender.isPending ? 'queueing…' : 'render again'}
            </Btn>
          </div>
          <div style={{ color: 'var(--text-3)' }}>replaces the current video when it finishes</div>
        </div>
      )}

      {/* Script */}
      {showScript && (
        <pre style={{
          marginTop: 10,
          padding: '10px 12px',
          background: 'var(--bg-2)',
          border: '1px solid var(--line-1)',
          borderRadius: 3,
          fontSize: 12,
          color: 'var(--text-1)',
          whiteSpace: 'pre-wrap',
          fontFamily: 'var(--font-mono)',
        }}>
          {job.script}
        </pre>
      )}

      {/* Time picker inline */}
      {showTimePicker && (
        <div style={{
          marginTop: 10,
          padding: '10px 12px',
          background: 'var(--bg-2)',
          border: '1px solid var(--line-1)',
          borderRadius: 3,
        }}>
          <div style={{ fontSize: 11, color: 'var(--text-2)', marginBottom: 8 }}>
            set upload time (utc)
          </div>
          <DateTimePicker compact value={null} onChange={setPickedTime} />
          <div style={{ marginTop: 8 }}>
            <Btn size='sm' variant='success' onClick={handleSetTime} disabled={!pickedTime || setTime.isPending}>
              {setTime.isPending ? 'saving…' : 'confirm'}
            </Btn>
          </div>
        </div>
      )}
    </div>
  )
}
