import React, { useState, useEffect } from 'react'
import DateTimePicker from '../ui/DateTimePicker'
import Btn from '../ui/Btn'
import VoiceSelector from '../ui/VoiceSelector'
import TemplateSelect from '../ui/TemplateSelect'
import { useSeries } from '../../hooks/useTemplates'
import { useSubmitBatch } from '../../hooks/useJobs'

const PRIVACY_OPTS = [
  { value: 'public',   label: 'public'   },
  { value: 'unlisted', label: 'unlisted' },
  { value: 'private',  label: 'private'  },
]

export default function SubmitForm() {
  const [content, setContent] = useState(() => sessionStorage.getItem('rf_content') || '')
  const [pickedTime, setPickedTime] = useState(null)
  const [privacy, setPrivacy] = useState('')
  const [voice, setVoice] = useState('')
  const [templateId, setTemplateId] = useState(() => Number(localStorage.getItem('rf_template')) || '')
  const [abOn, setAbOn] = useState(false)
  const [series, setSeries] = useState('')
  const { data: seriesData } = useSeries()
  const [templateB, setTemplateB] = useState('')
  const mutation = useSubmitBatch()

  const reelCount = (content.match(/^# ReelName:/gm) || []).length

  useEffect(() => {
    sessionStorage.setItem('rf_content', content)
  }, [content])

  // Listen for external load events (from Diary)
  useEffect(() => {
    const handleLoad = () => setContent(sessionStorage.getItem('rf_content') || '')
    window.addEventListener('rf_load_content', handleLoad)
    return () => window.removeEventListener('rf_load_content', handleLoad)
  }, [])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (reelCount === 0 || mutation.isLoading) return

    try {
      await mutation.mutateAsync({
        contentMd: content,
        uploadTime: pickedTime?.datetimeLocal,
        privacy,
        voice,
        templateId,
        templateBId: abOn ? (templateB || 'default') : '',
        series,
      })
      setContent('')
      sessionStorage.removeItem('rf_content')
    } catch (err) {
      // toast handled in hook
    }
  }

  const handleClear = () => {
    if (window.confirm('Clear all content?')) {
      setContent('')
      sessionStorage.removeItem('rf_content')
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      style={{ display: 'flex', flexDirection: 'column', gap: 0 }}
    >
      {/* Textarea */}
      <div style={{ display: 'flex', flexDirection: 'column', padding: '14px 16px', gap: 10 }}>
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          fontSize: 10,
          color: 'var(--text-2)',
          letterSpacing: '0.06em',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <span>CONTENT.MD</span>
            {content.length > 0 && (
              <button
                type='button'
                onClick={handleClear}
                style={{
                  background: 'none',
                  border: 'none',
                  color: 'var(--text-3)',
                  fontSize: 9,
                  cursor: 'pointer',
                  textDecoration: 'underline',
                  padding: 0,
                }}
              >
                CLEAR
              </button>
            )}
          </div>
          <span style={{ color: reelCount > 0 ? 'var(--accent)' : 'var(--text-3)', transition: 'color 0.2s' }}>
            {content.length > 0
              ? `${content.length} chars · ${reelCount} reel${reelCount !== 1 ? 's' : ''}`
              : '0 chars'}
          </span>
        </div>

        <textarea
          value={content}
          onChange={e => setContent(e.target.value)}
          placeholder={`# ReelName: stoic_discipline\n\n## Hook:\nMost people quit when it gets hard.\n\n## Conflict:\nThey think motivation is the answer.\n\n## Shift:\nDiscipline is a decision.\n\n## Punch:\nThe ones who win aren't more motivated.\nThey're more committed.\n\n## Engage:\nType IRON if this hit.\n\n---\n\n# ReelName: next_reel\n...`}
          style={{
            resize: 'vertical', // Allow user to resize if they want
            width: '100%',
            padding: '10px 12px',
            lineHeight: 1.7,
            fontSize: 12,
            color: 'var(--text-1)',
            background: 'var(--bg-0)',
            border: '1px solid var(--line-1)',
            borderRadius: 3,
            minHeight: 200, // Reasonable default
            maxHeight: 600,
          }}
        />
      </div>

      {/* Options */}
      <div style={{
        borderTop: '1px solid var(--line-0)',
        padding: '12px 16px',
        display: 'flex',
        flexDirection: 'column',
        gap: 16,
        background: 'var(--bg-1)',
      }}>
        {/* Template */}
        <div>
          <div style={{ fontSize: 10, color: 'var(--text-2)', letterSpacing: '0.06em', marginBottom: 7 }}>
            TEMPLATE — look, pacing and music for these reels
          </div>
          <TemplateSelect value={templateId} onChange={v => {
            setTemplateId(v)
            v ? localStorage.setItem('rf_template', String(v)) : localStorage.removeItem('rf_template')
          }} style={{ width: '100%', maxWidth: 360 }} />
          <label style={{ display: 'flex', gap: 6, alignItems: 'center', marginTop: 8, fontSize: 11, color: 'var(--text-1)', cursor: 'pointer' }}>
            <input type='checkbox' checked={abOn} onChange={e => setAbOn(e.target.checked)}
                   style={{ accentColor: 'var(--accent)' }} />
            make 2 versions (A/B) and pick the better one in review
          </label>
          {abOn && (
            <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginTop: 6, flexWrap: 'wrap' }}>
              <span style={{ fontSize: 11, color: 'var(--text-2)' }}>version B</span>
              <TemplateSelect value={templateB} onChange={setTemplateB} style={{ flex: 1, maxWidth: 300 }} />
              {String(templateB || '') === String(templateId || '') && (
                <span style={{ fontSize: 10, color: '#f5a623' }}>same template: only the images will differ</span>
              )}
            </div>
          )}
        </div>

        {/* Series */}
        {seriesData?.series?.some(s => s.active) && (
          <div>
            <div style={{ fontSize: 10, color: 'var(--text-2)', letterSpacing: '0.06em', marginBottom: 7 }}>
              SERIES — numbered title + tag on the video (or a # Series: line)
            </div>
            <select value={series} onChange={e => setSeries(e.target.value)} style={{
              width: '100%', maxWidth: 360, background: 'var(--bg-0)', color: 'var(--text-0)',
              border: '1px solid var(--line-1)', borderRadius: 3, padding: '7px 8px',
              fontFamily: 'var(--font-mono)', fontSize: 12,
            }}>
              <option value=''>no series</option>
              {seriesData.series.filter(s => s.active).map(s => (
                <option key={s.id} value={s.name}>{s.name} · next No. {s.next_no}</option>
              ))}
            </select>
          </div>
        )}

        {/* Voice selector */}
        <div>
          <VoiceSelector value={voice} onChange={setVoice} />
        </div>

        {/* Time picker */}
        <div>
          <div style={{ fontSize: 10, color: 'var(--text-2)', letterSpacing: '0.06em', marginBottom: 7 }}>
            UPLOAD TIME (UTC) — applies to all reels
          </div>
          <DateTimePicker value={pickedTime} onChange={setPickedTime} />
        </div>

        {/* Privacy */}
        <div>
          <div style={{ fontSize: 10, color: 'var(--text-2)', letterSpacing: '0.06em', marginBottom: 7 }}>
            VISIBILITY
          </div>
          <div style={{ display: 'flex', gap: 4, alignItems: 'center' }}>
            {PRIVACY_OPTS.map(opt => (
              <button
                key={opt.value}
                type='button'
                onClick={() => setPrivacy(p => p === opt.value ? '' : opt.value)}
                style={{
                  padding: '4px 12px',
                  fontSize: 11,
                  fontFamily: 'var(--font-mono)',
                  background: privacy === opt.value ? 'rgba(0,229,160,0.1)' : 'transparent',
                  border: `1px solid ${privacy === opt.value ? 'var(--accent)' : 'var(--line-1)'}`,
                  color: privacy === opt.value ? 'var(--accent)' : 'var(--text-2)',
                  borderRadius: 2,
                  cursor: 'pointer',
                  transition: 'all 0.1s',
                }}
              >
                {opt.label}
              </button>
            ))}
            {!privacy && (
              <span style={{ fontSize: 10, color: 'var(--text-3)', marginLeft: 6 }}>
                using env default
              </span>
            )}
          </div>
        </div>

        {/* Submit */}
        <Btn
          type='submit'
          variant='primary'
          size='lg'
          disabled={mutation.isLoading || reelCount === 0}
        >
          {mutation.isLoading
            ? 'queueing…'
            : reelCount > 0
              ? `queue ${reelCount} reel${reelCount !== 1 ? 's' : ''}${abOn ? ' × 2 versions' : ''} →`
              : 'paste a script above'}
        </Btn>
      </div>
    </form>
  )
}
