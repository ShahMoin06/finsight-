'use client'

import { useState } from 'react'
import { BackendNarrativeReports } from '@/types'

const SECTIONS: { key: keyof BackendNarrativeReports; label: string }[] = [
  { key: 'executive_summary', label: 'Summary' },
  { key: 'liquidity_commentary', label: 'Liquidity' },
  { key: 'profitability_commentary', label: 'Profitability' },
  { key: 'leverage_commentary', label: 'Leverage' },
  { key: 'cash_flow_commentary', label: 'Cash flow' },
  { key: 'yoy_commentary', label: 'Year over year' },
]

export default function Narrative({ reports }: { reports: BackendNarrativeReports }) {
  const available = SECTIONS.filter(s => reports[s.key]?.trim())
  const [active, setActive] = useState(available[0]?.key)
  if (!available.length || !active) return null

  return (
    <section className="panel" aria-labelledby="narrative-title">
      <h2 id="narrative-title" className="panel-title">Analyst commentary</h2>
      <div role="tablist" aria-label="Commentary sections" style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginBottom: 16 }}>
        {available.map(s => (
          <button
            key={s.key}
            role="tab"
            id={`tab-${s.key}`}
            aria-selected={active === s.key}
            aria-controls="narrative-panel"
            className="tab"
            onClick={() => setActive(s.key)}
          >
            {s.label}
          </button>
        ))}
      </div>
      <div id="narrative-panel" role="tabpanel" aria-labelledby={`tab-${active}`}>
        {reports[active].split(/\n{2,}/).map((para, i) => (
          <p key={i} style={{ margin: '0 0 12px', fontSize: 14, lineHeight: 1.65, color: 'var(--text2)', maxWidth: '72ch' }}>
            {para}
          </p>
        ))}
      </div>
    </section>
  )
}
