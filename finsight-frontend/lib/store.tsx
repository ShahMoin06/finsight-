'use client'

import React, { createContext, useContext, useEffect, useState, ReactNode } from 'react'
import { AnalysisResult } from '@/types'

interface StoreState {
  result: AnalysisResult | null
  meta: { company: string; sector: string } | null
  hydrated: boolean
  setAnalysis: (result: AnalysisResult, company: string, sector: string) => void
  clearAnalysis: () => void
}

const Store = createContext<StoreState | null>(null)
const KEY = 'finsight:last-analysis'

export function StoreProvider({ children }: { children: ReactNode }) {
  const [result, setResult] = useState<AnalysisResult | null>(null)
  const [meta, setMeta] = useState<{ company: string; sector: string } | null>(null)
  const [hydrated, setHydrated] = useState(false)

  // Survive a page refresh on /results: the analysis costs an LLM call to redo.
  useEffect(() => {
    try {
      const saved = sessionStorage.getItem(KEY)
      if (saved) {
        const parsed = JSON.parse(saved)
        setResult(parsed.result)
        setMeta(parsed.meta)
      }
    } catch {
      sessionStorage.removeItem(KEY)
    }
    setHydrated(true)
  }, [])

  const setAnalysis = (r: AnalysisResult, company: string, sector: string) => {
    setResult(r)
    setMeta({ company, sector })
    try {
      sessionStorage.setItem(KEY, JSON.stringify({ result: r, meta: { company, sector } }))
    } catch {
      /* storage full or disabled: keep the in-memory copy */
    }
  }

  const clearAnalysis = () => {
    setResult(null)
    setMeta(null)
    sessionStorage.removeItem(KEY)
  }

  return (
    <Store.Provider value={{ result, meta, hydrated, setAnalysis, clearAnalysis }}>
      {children}
    </Store.Provider>
  )
}

export function useStore() {
  const ctx = useContext(Store)
  if (!ctx) throw new Error('useStore must be used inside StoreProvider')
  return ctx
}
