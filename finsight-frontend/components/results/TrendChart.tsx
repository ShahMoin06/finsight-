'use client'

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { FinancialPeriod } from '@/types'
import { formatMoney, pctChange, toRupees } from '@/lib/format'

const LINES: { key: string; label: string; from: 'income_statement' | 'cash_flow' }[] = [
  { key: 'revenue', label: 'Revenue', from: 'income_statement' },
  { key: 'gross_profit', label: 'Gross profit', from: 'income_statement' },
  { key: 'ebitda', label: 'EBITDA', from: 'income_statement' },
  { key: 'profit_after_tax', label: 'Net profit', from: 'income_statement' },
  { key: 'cfo', label: 'Operating cash', from: 'cash_flow' },
]

export default function TrendChart({ current, prior }: { current: FinancialPeriod; prior: FinancialPeriod | null }) {
  const unit = current.unit || 'thousands'
  const data = LINES
    .map(l => ({
      name: l.label,
      current: current[l.from]?.[l.key] ?? null,
      prior: prior?.[l.from]?.[l.key] ?? null,
    }))
    .filter(d => d.current != null)
    .map(d => ({
      ...d,
      currentBn: toRupees(d.current!, unit) / 1e9,
      priorBn: d.prior != null ? toRupees(d.prior, unit) / 1e9 : null,
    }))

  if (data.length === 0) return null

  return (
    <section className="panel" aria-labelledby="trend-title">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 12, flexWrap: 'wrap' }}>
        <h2 id="trend-title" className="panel-title" style={{ margin: 0 }}>Headline figures</h2>
        <div style={{ display: 'flex', gap: 14, fontSize: 12, color: 'var(--text2)' }}>
          {prior && <Legend color="#5b6478" label={prior.reporting_period} />}
          <Legend color="var(--accent)" label={current.reporting_period} />
        </div>
      </div>

      <div style={{ height: 240, marginTop: 16 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} barGap={4} barCategoryGap="28%">
            <CartesianGrid vertical={false} stroke="rgba(255,255,255,0.06)" />
            <XAxis dataKey="name" tick={{ fill: '#8b92a8', fontSize: 12 }} axisLine={false} tickLine={false} />
            <YAxis tick={{ fill: '#7d869c', fontSize: 11, fontFamily: 'IBM Plex Mono, monospace' }}
              axisLine={false} tickLine={false} width={48} tickFormatter={v => `${v}bn`} />
            <Tooltip
              cursor={{ fill: 'rgba(255,255,255,0.03)' }}
              contentStyle={{ background: '#161b26', border: '1px solid rgba(255,255,255,0.12)', borderRadius: 8, fontSize: 12 }}
              labelStyle={{ color: '#e8eaf2' }}
              formatter={(v: number, name: string) => [`PKR ${v.toFixed(2)} bn`, name]}
            />
            {prior && <Bar dataKey="priorBn" name={prior.reporting_period} fill="#5b6478" radius={[4, 4, 0, 0]} />}
            <Bar dataKey="currentBn" name={current.reporting_period} fill="#00e5a0" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Same data as text: readable without the chart and by screen readers */}
      <dl style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: 12, margin: '16px 0 0' }}>
        {data.map(d => {
          const ch = pctChange(d.current, d.prior)
          return (
            <div key={d.name}>
              <dt style={{ fontSize: 12, color: 'var(--text3)' }}>{d.name}</dt>
              <dd className="num" style={{ margin: '4px 0 0', fontSize: 13 }}>
                {formatMoney(d.current, unit, current.currency)}
                {ch != null && (
                  <span style={{ marginLeft: 6, fontSize: 12, color: ch >= 0 ? 'var(--accent)' : 'var(--danger)' }}>
                    {ch >= 0 ? '+' : '−'}{Math.abs(ch).toFixed(1)}%
                  </span>
                )}
              </dd>
            </div>
          )
        })}
      </dl>
    </section>
  )
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
      <span style={{ width: 10, height: 10, borderRadius: 2, background: color }} aria-hidden />
      {label}
    </span>
  )
}
