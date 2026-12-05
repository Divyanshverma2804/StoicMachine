import React from 'react'

// Bottom sheet for phones: tap outside to close.
export default function Sheet({ title, onClose, children }) {
  return (
    <div onClick={onClose} style={{
      position: 'fixed', inset: 0, zIndex: 150, background: 'rgba(0,0,0,0.55)',
      display: 'flex', alignItems: 'flex-end', justifyContent: 'center',
    }}>
      <div onClick={e => e.stopPropagation()} style={{
        width: '100%', maxWidth: 520, maxHeight: '85dvh', overflowY: 'auto', background: 'var(--bg-1)',
        borderTop: '1px solid var(--line-1)', borderRadius: '14px 14px 0 0',
        padding: '10px 16px calc(18px + env(safe-area-inset-bottom))',
        display: 'flex', flexDirection: 'column', gap: 10, animation: 'fadeIn 0.15s ease',
      }}>
        <div style={{ width: 36, height: 4, borderRadius: 2, background: 'var(--line-2)', alignSelf: 'center' }} />
        {title && <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--text-0)' }}>{title}</div>}
        {children}
      </div>
    </div>
  )
}

export function SheetItem({ icon, label, sub, onClick, danger, disabled }) {
  return (
    <button onClick={onClick} disabled={disabled} style={{
      display: 'flex', alignItems: 'center', gap: 12, width: '100%', textAlign: 'left',
      padding: '12px 4px', background: 'none', border: 'none', borderTop: '1px solid var(--line-0)',
      color: danger ? '#ff6666' : 'var(--text-0)', fontFamily: 'var(--font-mono)', fontSize: 14,
      cursor: disabled ? 'default' : 'pointer', opacity: disabled ? 0.45 : 1,
    }}>
      <span style={{ width: 22, display: 'flex', justifyContent: 'center', color: danger ? '#ff6666' : 'var(--text-1)' }}>{icon}</span>
      <span style={{ flex: 1 }}>
        {label}
        {sub && <div style={{ fontSize: 11, color: 'var(--text-2)', marginTop: 2 }}>{sub}</div>}
      </span>
    </button>
  )
}
