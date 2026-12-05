import React, { useEffect, useMemo, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import { Play, Square, RotateCcw, Star, Copy, Plus, Trash2, ChevronDown, ChevronRight } from 'lucide-react'
import { useTemplates, useTemplateOptions, useTemplate, useTemplateStats } from '../../hooks/useTemplates'
import { useIsMobile } from '../../hooks/useIsMobile'
import {
  createTemplate, updateTemplate, deleteTemplate, makeDefaultTemplate, templateAudioUrl, errorText,
  fetchStarters, loadStarters,
} from '../../lib/api'
import { useQuery } from '@tanstack/react-query'

// ── What the editor shows, group by group ────────────────────────────
// t: num | bool | color | text | choice | file | words
const SECTIONS = ['hook', 'conflict', 'shift', 'punch', 'engage']

const GROUPS = [
  {
    key: 'voice', title: 'Voice',
    hint: 'Exaggeration: higher = more energy and faster. CFG weight: lower = slower, more deliberate.',
    fields: [
      { p: 'voice.sample', t: 'file', from: 'voices', label: 'voice sample', empty: 'server default voice',
        help: 'A voice picked on the job (New → speaker voice) still wins.' },
      { p: 'voice.pause_sentence', t: 'num', step: 0.01, label: 'pause between sentences (s)' },
      { p: 'voice.pause_section_scale', t: 'num', step: 0.05, label: 'section pauses × (multiplier)' },
      ...['conflict', 'shift', 'punch', 'engage'].map(s => (
        { p: `voice.pause_before.${s}`, t: 'num', step: 0.05, label: `pause before ${s} (s)` })),
      { p: 'voice.sections', t: 'sections', label: 'delivery per section',
        help: 'default is used for scripts without sections.' },
    ],
  },
  {
    key: 'music', title: 'Music',
    fields: [
      { p: 'music.track', t: 'file', from: 'audio', label: 'track', empty: 'no music' },
      { p: 'music.start_offset', t: 'num', step: 0.5, label: 'start the track at (s)',
        help: 'Skip a quiet intro, or start right on the drop.' },
      { p: 'music.volume_base', t: 'num', step: 0.01, label: 'volume under the voice' },
      { p: 'music.volume_punch', t: 'num', step: 0.01, label: 'volume at the punch' },
      { p: 'music.volume_outro', t: 'num', step: 0.01, label: 'volume in the outro' },
      { p: 'music.punch_swell', t: 'bool', label: 'swell at the punch' },
    ],
  },
  {
    key: 'sfx', title: 'Sound effects',
    fields: [
      { p: 'sfx.punch_hit', t: 'file', from: 'audio', label: 'hit on the punch line', empty: 'none' },
      { p: 'sfx.volume', t: 'num', step: 0.05, label: 'volume' },
    ],
  },
  {
    key: 'captions', title: 'Captions',
    fields: [
      { p: 'captions.font', t: 'file', from: 'fonts', label: 'font', short: true },
      { p: 'captions.hook_style', t: 'choice', label: 'hook style',
        labels: { word_flash: 'word by word', line: 'whole line', build: 'builds up' } },
      { p: 'captions.punch_style', t: 'choice', label: 'punch line', labels: { center: 'centred', slam: 'slams in' } },
      { p: 'captions.uppercase', t: 'bool', label: 'all capitals' },
      { p: 'captions.outline', t: 'bool', label: 'black outline on letters' },
      { p: 'captions.box', t: 'bool', label: 'dark box behind every line' },
      { p: 'captions.box_opacity', t: 'num', step: 0.05, label: 'box darkness' },
      { p: 'captions.hook_word_duration', t: 'num', step: 0.01, label: 'hook word time (s)' },
      { p: 'captions.size_hook', t: 'num', step: 1, label: 'hook size' },
      { p: 'captions.size_body', t: 'num', step: 1, label: 'body size' },
      { p: 'captions.size_power', t: 'num', step: 1, label: 'power word size' },
      { p: 'captions.size_punch', t: 'num', step: 1, label: 'punch size' },
      { p: 'captions.size_engage', t: 'num', step: 1, label: 'engage size' },
      { p: 'captions.color_text', t: 'color', label: 'text colour' },
      { p: 'captions.color_hook', t: 'color', label: 'hook colour' },
      { p: 'captions.color_power', t: 'color', label: 'power word colour' },
      { p: 'captions.color_punch', t: 'color', label: 'punch colour' },
      { p: 'captions.color_engage', t: 'color', label: 'engage colour' },
      { p: 'captions.power_pill', t: 'bool', label: 'pill behind power lines' },
      { p: 'captions.power_words', t: 'words', label: 'power words' },
      { p: 'captions.wrap_body', t: 'num', step: 1, label: 'body: letters per line' },
      { p: 'captions.wrap_punch', t: 'num', step: 1, label: 'punch: letters per line' },
      { p: 'captions.hook_y', t: 'num', step: 10, label: 'hook height (px from top)' },
      { p: 'captions.body_bottom_y', t: 'num', step: 10, label: 'body bottom (px from top)' },
    ],
  },
  {
    key: 'visuals', title: 'Visuals',
    fields: [
      { p: 'visuals.stock_folder', t: 'file', from: 'stock_folders', label: 'background images' },
      { p: 'visuals.stock_match', t: 'text', label: 'only images named with',
        help: 'Words, comma separated, e.g. candle, scroll, ink. Picks images whose file name has one of them. Empty = any image.' },
      { p: 'visuals.grade', t: 'choice', label: 'colour grade',
        labels: { none: 'natural', mono: 'black & white', noir: 'noir', warm: 'warm', cold: 'cold', sepia: 'sepia', teal_orange: 'teal & orange' } },
      { p: 'visuals.blur', t: 'num', step: 0.5, label: 'background blur' },
      { p: 'visuals.grain', t: 'num', step: 0.01, label: 'film grain' },
      { p: 'visuals.letterbox', t: 'num', step: 10, label: 'cinema bars (px)' },
      { p: 'visuals.flash_at_punch', t: 'bool', label: 'flash as the punch lands' },
      { p: 'visuals.switch_bg_at_shift', t: 'bool', label: 'new image at the shift' },
      { p: 'visuals.zoom_speed', t: 'num', step: 0.001, label: 'zoom speed' },
      { p: 'visuals.zoom_pulses', t: 'bool', label: 'zoom pulses' },
      ...SECTIONS.map(s => (
        { p: `visuals.overlay_${s === 'conflict' ? 'body' : s}`, t: 'num', step: 0.01,
          label: `darkening · ${s === 'conflict' ? 'body' : s}` })),
      { p: 'visuals.vignette', t: 'bool', label: 'vignette' },
      { p: 'visuals.progress_bar', t: 'bool', label: 'progress bar' },
      { p: 'visuals.color_bar', t: 'color', label: 'progress bar colour' },
      { p: 'visuals.watermark', t: 'bool', label: 'watermark' },
      { p: 'visuals.watermark_text', t: 'text', label: 'watermark text' },
      { p: 'visuals.watermark_opacity', t: 'num', step: 0.01, label: 'watermark opacity' },
      { p: 'visuals.series_label', t: 'bool', label: 'series tag at the top',
        help: 'e.g. THE SILENOR CODE · No. 12, on reels that belong to a series.' },
    ],
  },
  {
    key: 'outro', title: 'Outro',
    fields: [
      { p: 'outro.enabled', t: 'bool', label: 'show outro card' },
      { p: 'outro.hold', t: 'num', step: 0.1, label: 'length (s)' },
      { p: 'outro.title', t: 'text', label: 'title' },
      { p: 'outro.tagline', t: 'text', label: 'tagline' },
    ],
  },
]

// ── helpers ──────────────────────────────────────────────────────────
const getAt = (obj, path) => path.split('.').reduce((o, k) => (o == null ? o : o[k]), obj)
const setAt = (obj, path, value) => {
  const keys = path.split('.')
  const out = structuredClone(obj)
  let o = out
  keys.slice(0, -1).forEach(k => { o[k] = o[k] ?? {}; o = o[k] })
  o[keys[keys.length - 1]] = value
  return out
}
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)
const baseName = (p) => String(p || '').split('/').pop()

// ── view ─────────────────────────────────────────────────────────────
export default function TemplatesView() {
  const qc = useQueryClient()
  const list = useTemplates()
  const opts = useTemplateOptions()
  const [selected, setSelected] = useState(null)
  const templates = list.data?.templates || []

  useEffect(() => {
    if (!templates.length) return
    if (!selected || !templates.some(t => t.id === selected)) setSelected(list.data.default_id)
  }, [list.data]) // eslint-disable-line react-hooks/exhaustive-deps

  const refresh = (id) => {
    qc.invalidateQueries({ queryKey: ['templates'] })
    if (id) qc.invalidateQueries({ queryKey: ['template', id] })
  }

  const create = async (copyFrom) => {
    const base = copyFrom ? templates.find(t => t.id === copyFrom)?.name : null
    const name = prompt('Name for the new template', base ? `${base} copy` : 'New template')
    if (!name) return
    try {
      const t = await createTemplate({ name, copy_from: copyFrom || undefined })
      refresh()
      setSelected(t.id)
      toast.success(`created ${t.name}`)
    } catch (e) { toast.error(errorText(e)) }
  }

  return (
    <div style={{ height: '100%', overflowY: 'auto' }}>
      <div style={{
        maxWidth: 760, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 14,
        padding: '16px 16px calc(32px + env(safe-area-inset-bottom))',
      }}>
        <div style={{ fontSize: 12, color: 'var(--text-2)', lineHeight: 1.6 }}>
          A template is the look and sound of a reel: voice pacing, music, captions, visuals.
          Pick one when you queue scripts, or re-render a reel with another one from the Queue to compare.
        </div>

        {/* Template chips */}
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
          {templates.map(t => (
            <button key={t.id} onClick={() => setSelected(t.id)} style={chip(selected === t.id)}>
              {t.is_default && <Star size={11} fill='currentColor' />}
              {t.name}
              <span style={{ color: 'var(--text-3)', fontSize: 10 }}>{t.jobs}</span>
            </button>
          ))}
          <button onClick={() => create(null)} style={{ ...chip(false), borderStyle: 'dashed' }}>
            <Plus size={12} /> new
          </button>
        </div>

        <StarterPanel onLoaded={(id) => { refresh(); if (id) setSelected(id) }} />
        <StatsPanel />

        {list.isLoading && <Muted>loading templates…</Muted>}
        {list.isError && <Muted>could not load templates: {errorText(list.error)}</Muted>}
        {selected && opts.data && (
          <Editor key={selected} id={selected} opts={opts.data}
                  jobs={templates.find(t => t.id === selected)?.jobs ?? 0}
                  onChanged={() => refresh(selected)}
                  onDuplicate={() => create(selected)}
                  onDeleted={() => { setSelected(null); refresh() }} />
        )}
      </div>
    </div>
  )
}

function Editor({ id, opts, jobs, onChanged, onDuplicate, onDeleted }) {
  const tpl = useTemplate(id)
  const [draft, setDraft] = useState(null)
  const [name, setName] = useState('')
  const [notes, setNotes] = useState('')
  const [warnings, setWarnings] = useState([])
  const [saving, setSaving] = useState(false)
  const isMobile = useIsMobile()
  const [open, setOpen] = useState(() => (isMobile ? {} : { voice: true }))
  const [showJson, setShowJson] = useState(false)

  useEffect(() => {
    if (!tpl.data) return
    setDraft(tpl.data.settings)
    setName(tpl.data.name)
    setNotes(tpl.data.notes || '')
    setWarnings(tpl.data.warnings || [])
  }, [tpl.data])

  if (tpl.isLoading || !draft) return <Muted>loading…</Muted>
  if (tpl.isError) return <Muted>could not load: {errorText(tpl.error)}</Muted>

  const t = tpl.data
  const dirty = !same(draft, t.settings) || name !== t.name || notes !== (t.notes || '')
  const changedFromDefaults = (path) => !same(getAt(draft, path), getAt(opts.defaults, path))

  const save = async () => {
    setSaving(true)
    try {
      const r = await updateTemplate(id, { name, notes, settings: draft })
      setWarnings(r.warnings || [])
      setDraft(r.settings)
      onChanged()
      r.warnings?.length ? toast(`saved with ${r.warnings.length} warning(s)`, { icon: '⚠️' }) : toast.success('saved')
    } catch (e) { toast.error(errorText(e)) } finally { setSaving(false) }
  }

  const makeDefault = async () => {
    try { await makeDefaultTemplate(id); onChanged(); toast.success(`${t.name} is now the default`) }
    catch (e) { toast.error(errorText(e)) }
  }

  const remove = async () => {
    if (!confirm(`Delete "${t.name}"? Reels using it will use the default template.`)) return
    try { await deleteTemplate(id); onDeleted(); toast.success('deleted') }
    catch (e) { toast.error(errorText(e)) }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {/* Name + actions */}
      <Panel>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <input value={name} onChange={e => setName(e.target.value)} maxLength={80}
                 style={{ ...input, flex: '1 1 200px', fontSize: 14, fontWeight: 600 }} />
          {t.is_default
            ? <span style={{ fontSize: 11, color: 'var(--accent)', display: 'flex', gap: 4, alignItems: 'center' }}>
                <Star size={12} fill='currentColor' /> default
              </span>
            : <SmallBtn onClick={makeDefault}><Star size={12} /> make default</SmallBtn>}
          <SmallBtn onClick={onDuplicate}><Copy size={12} /> duplicate</SmallBtn>
          {!t.is_default && <SmallBtn danger onClick={remove}><Trash2 size={12} /> delete</SmallBtn>}
        </div>
        <textarea value={notes} onChange={e => setNotes(e.target.value)} rows={2} maxLength={2000}
                  placeholder='notes: what this template is for, what you changed…'
                  style={{ ...input, resize: 'vertical', fontSize: 12 }} />
        {t.is_default && (
          <Muted>
            The default is used for reels queued without a template, including autopilot reels.
          </Muted>
        )}
      </Panel>

      {warnings.length > 0 && (
        <div style={warnBox}>
          {warnings.map((w, i) => <div key={i}>⚠ {w}</div>)}
        </div>
      )}

      {/* Groups */}
      {GROUPS.map(g => {
        const changed = g.fields.filter(f => changedFromDefaults(f.p)).length
        const isOpen = !!open[g.key]
        return (
          <Panel key={g.key} pad={0}>
            <button onClick={() => setOpen(o => ({ ...o, [g.key]: !o[g.key] }))} style={groupHead}>
              {isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              <span style={{ flex: 1, textAlign: 'left' }}>{g.title}</span>
              {changed > 0 && <span style={{ color: 'var(--accent)', fontSize: 10 }}>{changed} changed</span>}
            </button>
            {isOpen && (
              <div style={{ padding: '4px 14px 12px', display: 'flex', flexDirection: 'column' }}>
                {g.hint && <Muted style={{ margin: '2px 0 8px' }}>{g.hint}</Muted>}
                {g.fields.map(f => (
                  <Field key={f.p} f={f} opts={opts}
                         value={getAt(draft, f.p)}
                         changed={changedFromDefaults(f.p)}
                         onChange={v => setDraft(d => setAt(d, f.p, v))}
                         onReset={() => setDraft(d => setAt(d, f.p, structuredClone(getAt(opts.defaults, f.p))))} />
                ))}
              </div>
            )}
          </Panel>
        )
      })}

      {/* Advanced */}
      <Panel pad={0}>
        <button onClick={() => setShowJson(v => !v)} style={groupHead}>
          {showJson ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          <span style={{ flex: 1, textAlign: 'left' }}>Advanced · JSON</span>
        </button>
        {showJson && <JsonEditor draft={draft} defaults={opts.defaults} onApply={setDraft} />}
      </Panel>

      {/* Save bar */}
      <div style={{
        position: 'sticky', bottom: 0, display: 'flex', gap: 8, alignItems: 'center',
        padding: '10px 0', background: 'var(--bg-0)', borderTop: '1px solid var(--line-0)',
      }}>
        <button onClick={save} disabled={!dirty || saving} style={primaryBtn(!dirty || saving)}>
          {saving ? 'saving…' : dirty ? 'save template' : 'saved'}
        </button>
        {dirty && (
          <SmallBtn onClick={() => { setDraft(t.settings); setName(t.name); setNotes(t.notes || '') }}>
            discard changes
          </SmallBtn>
        )}
        <span style={{ marginLeft: 'auto', fontSize: 10, color: 'var(--text-3)' }}>
          used by {jobs} reel{jobs === 1 ? '' : 's'} · saving doesn't re-render them
        </span>
      </div>
    </div>
  )
}

// ── one setting ──────────────────────────────────────────────────────
function Field({ f, value, opts, changed, onChange, onReset }) {
  const leaf = f.p.split('.').pop()
  const range = opts.ranges[leaf]

  let control
  if (f.t === 'num') {
    const [min, max] = range || [0, 100]
    const slider = (max - min) / f.step <= 2000
    control = (
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flex: 1, minWidth: 0 }}>
        {slider && (
          <input type='range' min={min} max={max} step={f.step} value={value ?? 0}
                 onChange={e => onChange(Number(e.target.value))}
                 style={{ flex: 1, minWidth: 60, accentColor: 'var(--accent)' }} />
        )}
        <input type='number' min={min} max={max} step={f.step} value={value ?? ''}
               onChange={e => e.target.value !== '' && onChange(Number(e.target.value))}
               style={{ ...input, width: 82, flex: slider ? 'none' : 1 }} />
      </div>
    )
  } else if (f.t === 'bool') {
    control = (
      <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', flex: 1 }}>
        <input type='checkbox' checked={!!value} onChange={e => onChange(e.target.checked)}
               style={{ accentColor: 'var(--accent)', width: 16, height: 16 }} />
        <span style={{ fontSize: 11, color: 'var(--text-2)' }}>{value ? 'on' : 'off'}</span>
      </label>
    )
  } else if (f.t === 'color') {
    control = (
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flex: 1 }}>
        <input type='color' value={value || '#ffffff'} onChange={e => onChange(e.target.value.toUpperCase())}
               style={{ width: 36, height: 26, padding: 0, border: '1px solid var(--line-2)', background: 'none' }} />
        <input value={value || ''} onChange={e => onChange(e.target.value)} maxLength={7}
               style={{ ...input, width: 90 }} />
      </div>
    )
  } else if (f.t === 'choice') {
    control = (
      <div style={{ display: 'flex', gap: 4, flex: 1, flexWrap: 'wrap' }}>
        {(opts.choices[leaf] || []).map(c => (
          <button key={c} onClick={() => onChange(c)} style={chip(value === c)}>{f.labels?.[c] || c}</button>
        ))}
      </div>
    )
  } else if (f.t === 'file') {
    const list = opts[f.from] || []
    const items = value && !list.includes(value) ? [value, ...list] : list
    const playable = f.from === 'audio' || f.from === 'voices'
    control = (
      <div style={{ display: 'flex', gap: 6, alignItems: 'center', flex: 1, minWidth: 0 }}>
        <select value={value || ''} onChange={e => onChange(e.target.value)}
                style={{ ...input, flex: 1, minWidth: 0 }}>
          {f.empty !== undefined && <option value=''>{f.empty}</option>}
          {items.map(v => <option key={v} value={v}>{f.short ? baseName(v) : v}</option>)}
        </select>
        {playable && value && <PlayButton path={value} />}
      </div>
    )
  } else if (f.t === 'words') {
    control = <WordsInput value={value || []} onChange={onChange} />
  } else if (f.t === 'sections') {
    const cell = { ...input, width: '100%', padding: '6px 4px', textAlign: 'center' }
    const [lo1, hi1] = opts.ranges.exaggeration || [0, 2]
    const [lo2, hi2] = opts.ranges.cfg_weight || [0, 1]
    control = (
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(70px, 1fr) 1fr 1fr', gap: 6, width: '100%', alignItems: 'center' }}>
        <span />
        <span style={{ fontSize: 10, color: 'var(--text-2)', textAlign: 'center' }}>energy (exaggeration)</span>
        <span style={{ fontSize: 10, color: 'var(--text-2)', textAlign: 'center' }}>pace (cfg weight)</span>
        {[...SECTIONS, 'default'].map(s => (
          <React.Fragment key={s}>
            <span style={{ fontSize: 12, color: 'var(--text-1)' }}>{s}</span>
            <input type='number' inputMode='decimal' step={0.05} min={lo1} max={hi1} value={value?.[s]?.exaggeration ?? ''}
                   onChange={e => e.target.value !== '' && onChange({ ...value, [s]: { ...value[s], exaggeration: Number(e.target.value) } })}
                   style={cell} />
            <input type='number' inputMode='decimal' step={0.05} min={lo2} max={hi2} value={value?.[s]?.cfg_weight ?? ''}
                   onChange={e => e.target.value !== '' && onChange({ ...value, [s]: { ...value[s], cfg_weight: Number(e.target.value) } })}
                   style={cell} />
          </React.Fragment>
        ))}
      </div>
    )
  } else {
    control = (
      <input value={value ?? ''} onChange={e => onChange(e.target.value)} maxLength={120}
             style={{ ...input, flex: 1, minWidth: 0 }} />
    )
  }

  const wide = f.t === 'words' || f.t === 'sections'
  return (
    <div style={{ padding: '7px 0', borderTop: '1px solid var(--line-0)' }}>
      <div style={{
        display: 'flex', gap: 10, alignItems: wide ? 'flex-start' : 'center',
        flexDirection: wide ? 'column' : 'row', flexWrap: 'wrap',
      }}>
        <div style={{
          width: wide ? 'auto' : 190, flexShrink: 0, fontSize: 12,
          color: changed ? 'var(--text-0)' : 'var(--text-2)', display: 'flex', alignItems: 'center', gap: 6,
        }}>
          {changed && <span title='changed from the default' style={dot} />}
          {f.label}
          {changed && (
            <button onClick={onReset} title='back to the default' style={iconBtn}><RotateCcw size={11} /></button>
          )}
        </div>
        <div style={{ display: 'flex', flex: 1, minWidth: 180, width: wide ? '100%' : undefined }}>{control}</div>
      </div>
      {f.help && <Muted style={{ marginTop: 4 }}>{f.help}</Muted>}
    </div>
  )
}

function WordsInput({ value, onChange }) {
  const [text, setText] = useState(value.join(', '))
  useEffect(() => { setText(value.join(', ')) }, [value.join(',')]) // eslint-disable-line react-hooks/exhaustive-deps
  const commit = () => onChange(
    [...new Set(text.split(/[\s,]+/).map(w => w.trim().toLowerCase()).filter(Boolean))])
  return (
    <textarea value={text} onChange={e => setText(e.target.value)} onBlur={commit} rows={3}
              style={{ ...input, width: '100%', resize: 'vertical', fontSize: 11, lineHeight: 1.6 }} />
  )
}

// One shared <audio> so only one preview plays at a time
let current = null
function PlayButton({ path }) {
  const [playing, setPlaying] = useState(false)
  const ref = useRef(null)
  useEffect(() => () => { ref.current?.pause() }, [])
  useEffect(() => { ref.current?.pause(); setPlaying(false) }, [path])

  const toggle = () => {
    if (playing) { ref.current?.pause(); setPlaying(false); return }
    current?.pause()
    const a = new Audio(templateAudioUrl(path))
    a.onended = () => setPlaying(false)
    a.onpause = () => setPlaying(false)
    a.play().then(() => { ref.current = a; current = a; setPlaying(true) })
      .catch(() => toast.error('could not play that file'))
  }
  return (
    <button onClick={toggle} title={playing ? 'stop' : 'listen'} style={{ ...iconBtn, padding: 6 }}>
      {playing ? <Square size={13} /> : <Play size={13} />}
    </button>
  )
}

function JsonEditor({ draft, defaults, onApply }) {
  // Only the changes from defaults, which is what gets stored
  const overrides = useMemo(() => diffObj(draft, defaults), [draft, defaults])
  const [text, setText] = useState(JSON.stringify(overrides, null, 2))
  const [err, setErr] = useState('')
  useEffect(() => { setText(JSON.stringify(overrides, null, 2)); setErr('') }, [overrides])

  const apply = () => {
    try {
      const parsed = JSON.parse(text || '{}')
      if (typeof parsed !== 'object' || Array.isArray(parsed) || parsed === null) throw new Error('needs a JSON object')
      onApply(mergeObj(structuredClone(defaults), parsed))
      setErr('')
      toast.success('applied, now save the template')
    } catch (e) { setErr(e.message) }
  }
  return (
    <div style={{ padding: '4px 14px 12px', display: 'flex', flexDirection: 'column', gap: 8 }}>
      <Muted>Only the settings that differ from the defaults. Paste one from another template to copy its look.</Muted>
      <textarea value={text} onChange={e => setText(e.target.value)} rows={10} spellCheck={false}
                style={{ ...input, fontSize: 11, lineHeight: 1.5, resize: 'vertical' }} />
      {err && <div style={{ fontSize: 11, color: '#ff6666' }}>{err}</div>}
      <div style={{ display: 'flex', gap: 6 }}>
        <SmallBtn onClick={apply}>apply JSON</SmallBtn>
        <SmallBtn onClick={() => { navigator.clipboard.writeText(text); toast.success('copied') }}>copy</SmallBtn>
      </div>
    </div>
  )
}

function diffObj(a, base) {
  const out = {}
  for (const k of Object.keys(a || {})) {
    const v = a[k], b = base?.[k]
    if (v && typeof v === 'object' && !Array.isArray(v) && b && typeof b === 'object' && !Array.isArray(b)) {
      const d = diffObj(v, b)
      if (Object.keys(d).length) out[k] = d
    } else if (!same(v, b)) out[k] = v
  }
  return out
}

function mergeObj(base, over) {
  for (const [k, v] of Object.entries(over)) {
    if (v && typeof v === 'object' && !Array.isArray(v) && base[k] && typeof base[k] === 'object') mergeObj(base[k], v)
    else base[k] = v
  }
  return base
}

// ── tiny UI bits ─────────────────────────────────────────────────────
const input = {
  background: 'var(--bg-0)', color: 'var(--text-0)', border: '1px solid var(--line-1)', borderRadius: 4,
  padding: '6px 8px', fontFamily: 'var(--font-mono)', fontSize: 12,
}
const chip = (on) => ({
  display: 'inline-flex', alignItems: 'center', gap: 6, padding: '5px 10px', borderRadius: 14,
  fontSize: 12, fontFamily: 'var(--font-mono)', cursor: 'pointer',
  background: on ? 'rgba(0,229,160,0.1)' : 'transparent',
  border: `1px solid ${on ? 'var(--accent)' : 'var(--line-1)'}`,
  color: on ? 'var(--accent)' : 'var(--text-1)',
})
const groupHead = {
  display: 'flex', alignItems: 'center', gap: 8, width: '100%', padding: '11px 14px', cursor: 'pointer',
  background: 'none', border: 'none', color: 'var(--text-0)', fontFamily: 'var(--font-mono)', fontSize: 13, fontWeight: 600,
}
const iconBtn = {
  display: 'inline-flex', alignItems: 'center', background: 'none', border: '1px solid var(--line-1)',
  borderRadius: 4, color: 'var(--text-2)', cursor: 'pointer', padding: 3,
}
const dot = { width: 6, height: 6, borderRadius: '50%', background: 'var(--accent)', flexShrink: 0 }
const warnBox = {
  fontSize: 12, color: '#f5a623', background: 'rgba(245,166,35,0.08)',
  border: '1px solid rgba(245,166,35,0.25)', borderRadius: 6, padding: '8px 10px', lineHeight: 1.6,
}
const primaryBtn = (off) => ({
  padding: '9px 18px', borderRadius: 6, border: 'none', fontFamily: 'var(--font-mono)', fontSize: 13, fontWeight: 700,
  background: off ? 'var(--bg-3)' : 'var(--accent)', color: off ? 'var(--text-2)' : '#000',
  cursor: off ? 'default' : 'pointer',
})

function Panel({ children, pad = 14 }) {
  return (
    <section style={{
      border: '1px solid var(--line-1)', borderRadius: 10, background: 'var(--bg-1)',
      padding: pad, display: 'flex', flexDirection: 'column', gap: 10,
    }}>{children}</section>
  )
}

function SmallBtn({ children, onClick, danger }) {
  return (
    <button onClick={onClick} style={{
      display: 'inline-flex', alignItems: 'center', gap: 5, padding: '5px 10px', borderRadius: 4,
      fontSize: 11, fontFamily: 'var(--font-mono)', cursor: 'pointer', background: 'transparent',
      border: `1px solid ${danger ? 'rgba(255,68,68,0.35)' : 'var(--line-2)'}`,
      color: danger ? '#ff6666' : 'var(--text-1)',
    }}>{children}</button>
  )
}

const Muted = ({ children, style }) => (
  <div style={{ fontSize: 11, color: 'var(--text-2)', lineHeight: 1.5, ...style }}>{children}</div>
)

// Which template does better on the channel (uploaded reels only)
function StatsPanel() {
  const { data = [] } = useTemplateStats()
  if (!data.length) return null
  const th = { textAlign: 'left', padding: '4px 8px', color: 'var(--text-2)', fontWeight: 400 }
  const td = { padding: '4px 8px', color: 'var(--text-0)', borderTop: '1px solid var(--line-0)' }
  return (
    <Panel>
      <div style={{ fontSize: 10, color: 'var(--text-2)', letterSpacing: '0.1em' }}>ON YOUTUBE · BY TEMPLATE</div>
      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
          <thead>
            <tr><th style={th}>template</th><th style={th}>uploads</th><th style={th}>median views</th>
                <th style={th}>total views</th><th style={th}>likes / 1k</th><th style={th}>A/B wins</th></tr>
          </thead>
          <tbody>
            {data.map(r => (
              <tr key={r.template}>
                <td style={td}>{r.template}</td>
                <td style={td}>{r.uploads}</td>
                <td style={td}>{r.median_views.toLocaleString()}</td>
                <td style={td}>{r.total_views.toLocaleString()}</td>
                <td style={td}>{r.likes_per_1k ?? '—'}</td>
                <td style={td}>{r.ab_wins}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Muted>Views refresh with ↻ stats on each reel. Compare medians once a template has 5+ uploads.</Muted>
    </Panel>
  )
}

// Ready-made Silenor looks
function StarterPanel({ onLoaded }) {
  const qc = useQueryClient()
  const { data = [] } = useQuery({ queryKey: ['starters'], queryFn: fetchStarters })
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const missing = data.filter(s => !s.template_id)

  const load = async (names) => {
    setBusy(true)
    try {
      const r = await loadStarters(names)
      qc.invalidateQueries({ queryKey: ['starters'] })
      onLoaded(r.created[0]?.id)
      if (r.warnings?.length) toast(`loaded, ${r.warnings.length} warning(s): ${r.warnings[0]}`, { icon: '⚠️', duration: 7000 })
      else toast.success(`added ${r.created.map(c => c.name).join(', ') || 'nothing new'}`)
    } catch (e) { toast.error(errorText(e)) } finally { setBusy(false) }
  }

  if (!data.length) return null
  return (
    <Panel pad={0}>
      <button onClick={() => setOpen(o => !o)} style={groupHead}>
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        <span style={{ flex: 1, textAlign: 'left' }}>Starter pack · Silenor looks</span>
        <span style={{ fontSize: 10, color: missing.length ? 'var(--accent)' : 'var(--text-3)' }}>
          {missing.length ? `${missing.length} to add` : 'all added'}
        </span>
      </button>
      {open && (
        <div style={{ padding: '0 14px 12px', display: 'flex', flexDirection: 'column', gap: 8 }}>
          {data.map(s => (
            <div key={s.name} style={{ display: 'flex', gap: 10, alignItems: 'flex-start', borderTop: '1px solid var(--line-0)', paddingTop: 8 }}>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 13, color: 'var(--text-0)', fontWeight: 600 }}>{s.name}</div>
                <Muted>{s.about}</Muted>
              </div>
              {s.template_id
                ? <span style={{ fontSize: 11, color: 'var(--text-3)', paddingTop: 4 }}>added</span>
                : <SmallBtn onClick={() => load([s.name])}><Plus size={12} /> add</SmallBtn>}
            </div>
          ))}
          {missing.length > 1 && (
            <div><SmallBtn onClick={() => load(missing.map(s => s.name))}>{busy ? 'adding…' : `add all ${missing.length}`}</SmallBtn></div>
          )}
          <Muted>Tip: make Silenor Signature the default so every reel (autopilot too) carries the brand look.</Muted>
        </div>
      )}
    </Panel>
  )
}
