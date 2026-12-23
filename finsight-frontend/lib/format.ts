/** Scale a reported figure (in the report's stated unit) to rupees. */
export function toRupees(value: number, unit = 'thousands'): number {
  const u = unit.toLowerCase()
  if (u.startsWith('million')) return value * 1_000_000
  if (u.startsWith('billion')) return value * 1_000_000_000
  if (u.startsWith('thousand')) return value * 1_000
  return value
}

/** PKR 48.6 bn / PKR 950 mn / PKR 12,400 */
export function formatMoney(value: number | null | undefined, unit = 'thousands', currency = 'PKR'): string {
  if (value == null || Number.isNaN(value)) return '—'
  const rs = toRupees(value, unit)
  const abs = Math.abs(rs)
  const sign = rs < 0 ? '−' : ''
  if (abs >= 1e9) return `${sign}${currency} ${(abs / 1e9).toFixed(1)} bn`
  if (abs >= 1e6) return `${sign}${currency} ${(abs / 1e6).toFixed(0)} mn`
  return `${sign}${currency} ${abs.toLocaleString('en-US', { maximumFractionDigits: 0 })}`
}

/** Percentage change, null when the base is missing or zero. */
export function pctChange(current?: number | null, prior?: number | null): number | null {
  if (current == null || prior == null || prior === 0) return null
  return ((current - prior) / Math.abs(prior)) * 100
}

export function signed(value: number, digits = 1, suffix = ''): string {
  const s = value.toFixed(digits)
  return `${value > 0 ? '+' : value < 0 ? '−' : ''}${s.replace('-', '')}${suffix}`
}

export function sectorLabel(value: string, sectors: { value: string; label: string }[]): string {
  return sectors.find(s => s.value === value)?.label ?? value
}
