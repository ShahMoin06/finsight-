'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { Download, FileSearch, Loader2, Plus } from 'lucide-react'
import { useStore } from '@/lib/store'
import { downloadReport, countComputedRatios, fetchDemoAnalysis, PSX_SECTORS } from '@/lib/api'
import { sectorLabel } from '@/lib/format'
import ExtractionTriage from '@/components/ExtractionTriage'
import ScoreStrip from '@/components/results/ScoreStrip'
import RatioTable from '@/components/results/RatioTable'
import FlagList from '@/components/results/FlagList'
import TrendChart from '@/components/results/TrendChart'
import Narrative from '@/components/results/Narrative'
import { HealthScore } from '@/types'

export default function ResultsPage() {
  const router = useRouter()
  const { result, meta, hydrated, clearAnalysis, setAnalysis } = useStore()
  const [downloading, setDownloading] = useState(false)
  const [downloadError, setDownloadError] = useState<string | null>(null)
  const [showNarrative, setShowNarrative] = useState(false)
  const [demoState, setDemoState] = useState<'idle' | 'loading' | 'failed'>('idle')

  // Shareable link: /results?demo=1 opens the demo company directly.
  useEffect(() => {
    if (!hydrated || result || demoState !== 'idle') return
    if (new URLSearchParams(window.location.search).get('demo') !== '1') return
    setDemoState('loading')
    fetchDemoAnalysis()
      .then(r => { setAnalysis(r, r.metadata.company_name, r.metadata.sector); setDemoState('idle') })
      .catch(() => setDemoState('failed'))
  }, [hydrated, result, demoState, setAnalysis])

  if (!hydrated || demoState === 'loading') return <ResultsSkeleton />

  if (!result) {
    return (
      <div style={{ flex: 1, display: 'grid', placeItems: 'center', padding: 24 }}>
        <div style={{ textAlign: 'center', maxWidth: 420 }}>
          <FileSearch size={32} color="var(--text3)" aria-hidden />
          <h1 style={{ fontFamily: 'Syne, sans-serif', fontSize: 22, margin: '14px 0 8px' }}>No analysis yet</h1>
          <p style={{ color: 'var(--text2)', fontSize: 14, lineHeight: 1.6, margin: '0 0 20px' }}>
            {demoState === 'failed'
              ? 'The demo needs the backend. Start it with `python app.py` in the finsight folder, then reload.'
              : 'Upload a PSX annual report, or open the demo company to see what the dashboard shows.'}
          </p>
          <Link href="/upload" className="btn btn-primary">Start an analysis</Link>
        </div>
      </div>
    )
  }

  const md = result.metadata
  const company = md.company_name || meta?.company || 'Company'
  const sector = sectorLabel(md.sector || meta?.sector || '', PSX_SECTORS)
  const current = md.reporting_period || 'Current'
  const prior = md.prior_period ?? result.financials?.prior?.reporting_period ?? null
  const newAnalysis = () => { clearAnalysis(); router.push('/upload') }

  if (countComputedRatios(result.ratios) === 0 || result.data_quality?.insufficient_data) {
    return (
      <div style={{ flex: 1, overflowY: 'auto', padding: 24 }}>
        <ExtractionTriage
          company={company}
          dataQuality={result.data_quality}
          extractionNotes={md.notes}
          onOpenNarrative={() => setShowNarrative(true)}
          onNewAnalysis={newAnalysis}
        />
        {showNarrative && (
          <div style={{ maxWidth: 640, margin: '16px auto 0' }}>
            <Narrative reports={result.narrative_reports} />
          </div>
        )}
      </div>
    )
  }

  const handleDownload = async () => {
    setDownloading(true)
    setDownloadError(null)
    try {
      const blob = await downloadReport(company, md.sector || '', result.ratios, result.red_flags,
        result.narrative_reports, result.summary, result.scores)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${company.replace(/[^\w]+/g, '_')}_FinSight_Report.pdf`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      setDownloadError(e instanceof Error ? e.message : 'Download failed')
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div style={{ flex: 1, overflowY: 'auto' }}>
      <div style={{ maxWidth: 1180, margin: '0 auto', padding: '28px 24px 48px', display: 'flex', flexDirection: 'column', gap: 16 }}>

        <header style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', justifyContent: 'space-between', gap: 16, marginBottom: 8 }}>
          <div>
            <h1 style={{ fontFamily: 'Syne, sans-serif', fontSize: 28, fontWeight: 700, letterSpacing: '-0.02em', margin: 0, textWrap: 'balance' }}>
              {company}
            </h1>
            <p style={{ margin: '8px 0 0', color: 'var(--text2)', fontSize: 13, display: 'flex', flexWrap: 'wrap', gap: '4px 14px' }}>
              {sector && <span>{sector}</span>}
              <span>{prior ? `${current} compared with ${prior}` : current}</span>
              {md.extraction_confidence != null && !md.is_demo && (
                <span>Extraction confidence <span className="num">{Math.round(md.extraction_confidence * 100)}%</span></span>
              )}
              {md.is_demo && (
                <span style={{ color: 'var(--amber)' }}>Demo data: fictional company, illustrative figures</span>
              )}
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button className="btn" onClick={newAnalysis}><Plus size={16} aria-hidden />New analysis</button>
            <button className="btn btn-primary" onClick={handleDownload} disabled={downloading}>
              {downloading ? <Loader2 size={16} className="animate-spin-slow" aria-hidden /> : <Download size={16} aria-hidden />}
              {downloading ? 'Preparing PDF…' : 'Download PDF report'}
            </button>
          </div>
        </header>

        {downloadError && (
          <div role="alert" style={{ padding: '10px 14px', borderRadius: 10, fontSize: 13, color: 'var(--danger)',
            background: 'rgba(255,77,77,0.08)', border: '1px solid rgba(255,77,77,0.25)' }}>
            Could not build the PDF: {downloadError}. Check that the backend is running, then try again.
          </div>
        )}

        {result.scores && <ScoreStrip scores={result.scores} />}

        <div className="results-row results-row--trend">
          {result.financials?.current
            ? <TrendChart current={result.financials.current} prior={result.financials.prior} />
            : null}
          <FlagList flags={result.red_flags} />
        </div>

        <div className="results-row results-row--ratios">
          {result.scores?.health && (
            <CategoryScores now={result.scores.health} before={result.scores.health_prior} current={current} prior={prior} />
          )}
          <RatioTable ratios={result.ratios} prior={result.ratios_prior} currentLabel={current} priorLabel={prior} />
        </div>

        <Narrative reports={result.narrative_reports} />

        {md.notes && (
          <p style={{ fontSize: 12, color: 'var(--text3)', lineHeight: 1.6, margin: 0, maxWidth: '90ch' }}>
            Extraction notes: {md.notes}
          </p>
        )}
      </div>
    </div>
  )
}

const CATEGORY_LABEL: Record<string, string> = {
  liquidity: 'Liquidity', profitability: 'Profitability', leverage: 'Leverage', efficiency: 'Efficiency',
}

function CategoryScores({ now, before, current, prior }: {
  now: HealthScore; before: HealthScore | null; current: string; prior: string | null
}) {
  const color = (v: number) => (v >= 65 ? 'var(--accent)' : v >= 40 ? 'var(--amber)' : 'var(--danger)')
  return (
    <section className="panel" aria-labelledby="cat-title">
      <h2 id="cat-title" className="panel-title">Health by category</h2>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        {Object.entries(now.categories).map(([cat, v]) => {
          const p = before?.categories?.[cat as keyof HealthScore['categories']]
          return (
            <div key={cat}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 6 }}>
                <span>{CATEGORY_LABEL[cat] ?? cat}</span>
                <span className="num" style={{ color: v == null ? 'var(--text3)' : 'var(--text1)' }}>
                  {v == null ? 'no data' : v}
                  {v != null && p != null && p !== v && (
                    <span style={{ color: 'var(--text3)', marginLeft: 8, fontSize: 12 }}>was {p}</span>
                  )}
                </span>
              </div>
              <div style={{ position: 'relative', height: 6, borderRadius: 3, background: 'var(--surface3)' }}
                role="img" aria-label={`${CATEGORY_LABEL[cat]}: ${v ?? 'no data'} out of 100`}>
                {v != null && <div style={{ width: `${v}%`, height: '100%', borderRadius: 3, background: color(v) }} />}
                {p != null && (
                  <span title={`${prior}: ${p}`} style={{ position: 'absolute', left: `${p}%`, top: -3, width: 2, height: 12,
                    background: 'var(--text2)', borderRadius: 1, transform: 'translateX(-50%)' }} />
                )}
              </div>
            </div>
          )
        })}
      </div>
      {prior && (
        <p style={{ margin: '16px 0 0', fontSize: 12, color: 'var(--text3)' }}>
          Bars show {current}; the tick marks {prior}.
        </p>
      )}
    </section>
  )
}

function ResultsSkeleton() {
  return (
    <div style={{ flex: 1, padding: '28px 24px', maxWidth: 1180, margin: '0 auto', width: '100%' }} aria-busy="true" aria-label="Loading analysis">
      <div className="skeleton" style={{ height: 32, width: 320 }} />
      <div className="skeleton" style={{ height: 16, width: 220, marginTop: 12 }} />
      <div className="skeleton" style={{ height: 170, marginTop: 28 }} />
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginTop: 16 }}>
        <div className="skeleton" style={{ height: 300 }} />
        <div className="skeleton" style={{ height: 300 }} />
      </div>
    </div>
  )
}
