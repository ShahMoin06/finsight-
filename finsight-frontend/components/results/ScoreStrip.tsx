'use client'

import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react'
import { Scores, ZZone } from '@/types'

const GRADE_COLOR: Record<string, string> = {
  A: 'var(--accent)', B: 'var(--accent)', C: 'var(--amber)', D: 'var(--danger)', E: 'var(--danger)',
}
const ZONE: Record<ZZone, { label: string; color: string; note: string }> = {
  safe: { label: 'Safe zone', color: 'var(--accent)', note: 'Low near-term distress risk' },
  grey: { label: 'Grey zone', color: 'var(--amber)', note: 'Watch closely: mixed signals' },
  distress: { label: 'Distress zone', color: 'var(--danger)', note: 'Elevated bankruptcy risk' },
  insufficient_data: { label: 'Not enough data', color: 'var(--text3)', note: '' },
}

// Z'' (EM) thresholds; the scale shows 2 → 9 so both cut-offs sit inside it.
const Z_MIN = 2, Z_MAX = 9, Z_DISTRESS = 4.35, Z_SAFE = 5.85
const zPos = (z: number) => `${Math.max(0, Math.min(100, ((z - Z_MIN) / (Z_MAX - Z_MIN)) * 100))}%`

function Delta({ now, before, digits = 0 }: { now: number; before: number | null | undefined; digits?: number }) {
  if (before == null) return null
  const d = now - before
  const Icon = d > 0 ? ArrowUpRight : d < 0 ? ArrowDownRight : Minus
  const color = d > 0 ? 'var(--accent)' : d < 0 ? 'var(--danger)' : 'var(--text3)'
  return (
    <span className="num" style={{ display: 'inline-flex', alignItems: 'center', gap: 2, fontSize: 12, color }}>
      <Icon size={14} strokeWidth={2} aria-hidden />
      {Math.abs(d).toFixed(digits)} vs prior
    </span>
  )
}

export default function ScoreStrip({ scores }: { scores: Scores }) {
  const { health, health_prior, altman_z: z, altman_z_prior: zPrior, dupont: dp } = scores
  const zone = ZONE[z.zone]

  return (
    <section
      aria-label="Composite scores"
      className="panel"
      style={{ padding: 0, display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))' }}
    >
      {/* Health score */}
      <div style={{ padding: 20, borderRight: '1px solid var(--border)' }}>
        <h2 className="panel-title">Financial health</h2>
        {health.score != null ? (
          <>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: 10 }}>
              <span className="num" style={{ fontSize: 40, fontWeight: 500, lineHeight: 1 }}>{health.score}</span>
              <span style={{ color: 'var(--text3)', fontSize: 14 }}>/ 100</span>
              <span style={{
                marginLeft: 'auto', fontFamily: 'Syne, sans-serif', fontWeight: 700, fontSize: 22,
                color: GRADE_COLOR[health.grade ?? 'C'],
              }} aria-label={`Grade ${health.grade}`}>
                {health.grade}
              </span>
            </div>
            <div style={{ marginTop: 8 }}>
              <Delta now={health.score} before={health_prior?.score} />
            </div>
            <p style={{ margin: '12px 0 0', fontSize: 12, color: 'var(--text2)', lineHeight: 1.5 }}>
              Average of {health.ratios_used} ratio checks across four categories
              {health.flag_penalty > 0 && `, minus ${health.flag_penalty} for high-severity flags`}.
            </p>
          </>
        ) : (
          <p style={{ color: 'var(--text3)', fontSize: 13 }}>Too few ratios extracted to score.</p>
        )}
      </div>

      {/* Altman Z'' */}
      <div style={{ padding: 20, borderRight: '1px solid var(--border)' }}>
        <h2 className="panel-title">Altman Z″-score (emerging markets)</h2>
        {z.score != null ? (
          <>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: 10 }}>
              <span className="num" style={{ fontSize: 40, fontWeight: 500, lineHeight: 1 }}>{z.score.toFixed(2)}</span>
              <span style={{ color: zone.color, fontSize: 13, fontWeight: 500 }}>{zone.label}</span>
            </div>
            <div style={{ marginTop: 8 }}>
              <Delta now={z.score} before={zPrior?.score} digits={2} />
            </div>
            {/* Zone scale */}
            <div style={{ position: 'relative', marginTop: 18, height: 6, borderRadius: 3, overflow: 'visible',
              background: `linear-gradient(90deg, rgba(255,77,77,.55) 0 ${zPos(Z_DISTRESS)}, rgba(245,166,35,.55) ${zPos(Z_DISTRESS)} ${zPos(Z_SAFE)}, rgba(0,229,160,.55) ${zPos(Z_SAFE)} 100%)` }}
              role="img" aria-label={`Z-score ${z.score.toFixed(2)} on a scale from distress below 4.35 to safe above 5.85`}>
              <span style={{ position: 'absolute', left: zPos(z.score), top: -4, width: 3, height: 14,
                background: 'var(--text1)', borderRadius: 2, transform: 'translateX(-50%)' }} />
            </div>
            <div className="num" style={{ position: 'relative', height: 16, marginTop: 6, fontSize: 11, color: 'var(--text3)' }}>
              <span style={{ position: 'absolute', left: zPos(Z_DISTRESS), transform: 'translateX(-50%)' }}>4.35</span>
              <span style={{ position: 'absolute', left: zPos(Z_SAFE), transform: 'translateX(-50%)' }}>5.85</span>
            </div>
          </>
        ) : (
          <p style={{ color: 'var(--text3)', fontSize: 13, lineHeight: 1.5 }}>
            Missing inputs: {z.missing_inputs.map(m => m.replaceAll('_', ' ')).join(', ')}.
          </p>
        )}
      </div>

      {/* DuPont */}
      <div style={{ padding: 20 }}>
        <h2 className="panel-title">What drives return on equity</h2>
        {dp.roe != null ? (
          <>
            <div className="num" style={{ display: 'grid', gridTemplateColumns: 'repeat(3, auto) 1fr', alignItems: 'end', columnGap: 10, rowGap: 4 }}>
              {[
                ['Margin', `${dp.net_margin!.toFixed(1)}%`],
                ['Turnover', `${dp.asset_turnover!.toFixed(2)}x`],
                ['Leverage', `${dp.equity_multiplier!.toFixed(2)}x`],
              ].map(([label, v], i) => (
                <div key={label} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  <span style={{ fontFamily: 'DM Sans, sans-serif', fontSize: 11, color: 'var(--text3)' }}>{label}</span>
                  <span style={{ fontSize: 17 }}>{v}{i < 2 && <span style={{ color: 'var(--text3)', marginLeft: 10 }}>×</span>}</span>
                </div>
              ))}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 4, alignItems: 'flex-end' }}>
                <span style={{ fontFamily: 'DM Sans, sans-serif', fontSize: 11, color: 'var(--text3)' }}>ROE</span>
                <span style={{ fontSize: 17, color: 'var(--accent)' }}>= {dp.roe.toFixed(1)}%</span>
              </div>
            </div>
            <p style={{ margin: '16px 0 0', fontSize: 12, color: 'var(--text2)', lineHeight: 1.5 }}>
              Mostly driven by <span style={{ color: 'var(--text1)' }}>{dp.driver}</span>.
            </p>
          </>
        ) : (
          <p style={{ color: 'var(--text3)', fontSize: 13 }}>Needs net margin, asset turnover and equity.</p>
        )}
      </div>
    </section>
  )
}
