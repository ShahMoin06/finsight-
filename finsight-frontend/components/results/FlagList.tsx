'use client'

import { AlertOctagon, AlertTriangle, Info, ShieldCheck } from 'lucide-react'
import { RedFlag } from '@/types'

const LEVEL = {
  HIGH: { label: 'High', color: 'var(--danger)', bg: 'rgba(255,77,77,0.08)', Icon: AlertOctagon },
  MEDIUM: { label: 'Medium', color: 'var(--amber)', bg: 'rgba(245,166,35,0.08)', Icon: AlertTriangle },
  LOW: { label: 'Low', color: 'var(--blue)', bg: 'rgba(77,159,255,0.08)', Icon: Info },
} as const

export default function FlagList({ flags }: { flags: RedFlag[] }) {
  const counts = { HIGH: 0, MEDIUM: 0, LOW: 0 }
  flags.forEach(f => { counts[f.priority] = (counts[f.priority] ?? 0) + 1 })

  return (
    <section className="panel" aria-labelledby="flags-title">
      <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 12, marginBottom: 14 }}>
        <h2 id="flags-title" className="panel-title" style={{ margin: 0 }}>Risk flags</h2>
        <div className="num" style={{ display: 'flex', gap: 12, fontSize: 12 }}>
          {(Object.keys(LEVEL) as (keyof typeof LEVEL)[]).map(k => (
            <span key={k} style={{ color: counts[k] ? LEVEL[k].color : 'var(--text3)' }}>
              {counts[k]} {LEVEL[k].label.toLowerCase()}
            </span>
          ))}
        </div>
      </div>

      {flags.length === 0 ? (
        <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start', padding: '8px 0', color: 'var(--text2)', fontSize: 13 }}>
          <ShieldCheck size={18} color="var(--accent)" aria-hidden />
          No threshold or year-over-year rule fired. That is a good sign, not a guarantee: read the notes to the accounts.
        </div>
      ) : (
        <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
          {flags.map((f, i) => {
            const lvl = LEVEL[f.priority] ?? LEVEL.LOW
            return (
              <li key={i} style={{
                display: 'grid', gridTemplateColumns: '20px 1fr', gap: 12, padding: '12px 14px',
                borderRadius: 10, background: lvl.bg, border: '1px solid var(--border)',
              }}>
                <lvl.Icon size={18} color={lvl.color} aria-label={`${lvl.label} severity`} style={{ marginTop: 1 }} />
                <div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'baseline' }}>
                    <span style={{ fontWeight: 500, fontSize: 13, color: 'var(--text1)' }}>{f.title}</span>
                    {f.category && <span style={{ fontSize: 12, color: 'var(--text3)' }}>{f.category}</span>}
                  </div>
                  <p style={{ margin: '4px 0 0', fontSize: 13, lineHeight: 1.55, color: 'var(--text2)', maxWidth: '72ch' }}>
                    {f.description}
                  </p>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
