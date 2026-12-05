import React from 'react'
import { useTemplates } from '../../hooks/useTemplates'

// Template dropdown. value '' = the default template.
export default function TemplateSelect({ value, onChange, style }) {
  const { data } = useTemplates()
  const templates = data?.templates || []
  const def = templates.find(t => t.is_default)
  return (
    <select
      value={value ?? ''}
      onChange={e => onChange(e.target.value ? Number(e.target.value) : '')}
      style={{
        background: 'var(--bg-0)', color: 'var(--text-0)', border: '1px solid var(--line-1)',
        borderRadius: 3, padding: '5px 8px', fontFamily: 'var(--font-mono)', fontSize: 12, ...style,
      }}
    >
      <option value=''>{def ? `${def.name} (default)` : 'default template'}</option>
      {templates.filter(t => !t.is_default).map(t => (
        <option key={t.id} value={t.id}>{t.name}</option>
      ))}
    </select>
  )
}
