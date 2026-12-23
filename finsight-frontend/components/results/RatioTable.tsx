'use client'

import { FinancialRatios } from '@/types'
import { RATIO_META, getRatioStatus, RatioStatus } from '@/lib/api'

const STATUS: Record<RatioStatus, { label: string; color: string; bg: string }> = {
  good: { label: 'Healthy', color: 'var(--accent)', bg: 'rgba(0,229,160,0.1)' },
  warn: { label: 'Marginal', color: 'var(--amber)', bg: 'rgba(245,166,35,0.1)' },
  danger: { label: 'Concern', color: 'var(--danger)', bg: 'rgba(255,77,77,0.1)' },
}

// Lower is better for leverage: an increase is a deterioration.
const LOWER_IS_BETTER = new Set(['debt_to_equity'])

export default function RatioTable({
  ratios, prior, currentLabel, priorLabel,
}: {
  ratios: FinancialRatios
  prior?: FinancialRatios | null
  currentLabel: string
  priorLabel?: string | null
}) {
  const rows = Object.entries(RATIO_META).filter(([key]) => ratios[key as keyof FinancialRatios] != null)
  const groups = Array.from(new Set(rows.map(([, m]) => m.category)))

  const th: React.CSSProperties = {
    textAlign: 'right', fontWeight: 500, fontSize: 12, color: 'var(--text3)', padding: '0 12px 10px',
    borderBottom: '1px solid var(--border)', whiteSpace: 'nowrap',
  }

  return (
    <section className="panel" aria-labelledby="ratio-table-title" style={{ overflowX: 'auto' }}>
      <h2 id="ratio-table-title" className="panel-title">Ratio breakdown</h2>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13, minWidth: 560 }}>
        <thead>
          <tr>
            <th style={{ ...th, textAlign: 'left', paddingLeft: 0 }}>Metric</th>
            {prior && priorLabel && <th style={th}>{priorLabel}</th>}
            <th style={th}>{currentLabel}</th>
            {prior && <th style={th}>Change</th>}
            <th style={{ ...th, paddingRight: 0 }}>Status</th>
          </tr>
        </thead>
        {groups.map(group => (
          <tbody key={group}>
            <tr>
              <th colSpan={5} scope="colgroup" style={{
                textAlign: 'left', fontSize: 12, fontWeight: 500, color: 'var(--text2)', padding: '16px 0 6px',
              }}>{group}</th>
            </tr>
            {rows.filter(([, m]) => m.category === group).map(([key, meta]) => {
              const v = ratios[key as keyof FinancialRatios]!
              const p = prior?.[key as keyof FinancialRatios]
              const status = STATUS[getRatioStatus(key, v)]
              const diff = p != null ? v - p : null
              const better = diff == null || diff === 0 ? null : (diff > 0) !== LOWER_IS_BETTER.has(key)
              return (
                <tr key={key} style={{ borderTop: '1px solid var(--border)' }}>
                  <td style={{ padding: '10px 0', color: 'var(--text1)' }}>{meta.label}</td>
                  {prior && priorLabel && (
                    <td className="num" style={{ padding: '10px 12px', textAlign: 'right', color: 'var(--text3)' }}>
                      {p != null ? meta.format(p) : '—'}
                    </td>
                  )}
                  <td className="num" style={{ padding: '10px 12px', textAlign: 'right' }}>{meta.format(v)}</td>
                  {prior && (
                    <td className="num" style={{
                      padding: '10px 12px', textAlign: 'right', fontSize: 12,
                      color: better == null ? 'var(--text3)' : better ? 'var(--accent)' : 'var(--danger)',
                    }}>
                      {diff == null ? '—' : `${diff > 0 ? '+' : diff < 0 ? '−' : ''}${meta.format(Math.abs(diff))}`}
                    </td>
                  )}
                  <td style={{ padding: '10px 0', textAlign: 'right' }}>
                    <span style={{
                      display: 'inline-block', padding: '2px 8px', borderRadius: 6, fontSize: 12,
                      color: status.color, background: status.bg,
                    }}>{status.label}</span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        ))}
      </table>
    </section>
  )
}
