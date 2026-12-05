import React from 'react'
import Btn from '../ui/Btn'
import { useAutopilot, useRunAutopilot } from '../../hooks/useJobs'

// Compact status line for the autopilot (LLM script generator) in the queue header.
export default function AutopilotBar() {
  const { data: ap } = useAutopilot()
  const run = useRunAutopilot()
  if (!ap) return null

  const dot = ap.active ? (ap.last_error ? '#ff4444' : 'var(--accent)') : 'var(--text-3)'
  const label = !ap.configured ? 'off · set GROQ_API_KEY'
    : !ap.enabled ? 'off'
    : ap.running ? 'writing…'
    : `on · ${ap.awaiting_review}/${ap.max_awaiting} to review · ${ap.created_last_24h}/${ap.daily_limit} today`

  const title = [
    ap.last_error && `last error: ${ap.last_error}`,
    ap.last_result && `last run: ${JSON.stringify(ap.last_result)}`,
    `model: ${ap.model}`,
    `runs when nothing is upcoming in the next ${ap.lookahead_hours}h (checks every ${ap.interval_minutes}m)`,
    ap.notifications ? 'phone notifications: on' : 'phone notifications: off (set NTFY_TOPIC)',
  ].filter(Boolean).join('\n')

  return (
    <div title={title} style={{ display: 'flex', alignItems: 'center', gap: 8, marginLeft: 'auto' }}>
      <span style={{ width: 6, height: 6, borderRadius: '50%', background: dot, display: 'inline-block' }} />
      <span style={{ letterSpacing: '0.06em' }}>AUTOPILOT {label.toUpperCase()}</span>
      {ap.active && (
        <Btn size='sm' onClick={() => run.mutate()} disabled={run.isPending || ap.running}>
          {ap.running || run.isPending ? '…' : 'write now'}
        </Btn>
      )}
    </div>
  )
}
