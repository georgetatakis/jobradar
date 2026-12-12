import type { components } from '../api/schema'

type RankedJob = components['schemas']['RankedJob']

export const shortDate = (s: string) =>
  new Date(s).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })

export function ago(iso: string, now: number): string {
  const min = Math.floor((now - Date.parse(iso)) / 60_000)
  if (min < 1) return 'just now'
  if (min < 60) return `${min} min ago`
  const h = Math.round(min / 60)
  if (h < 48) return `${h} h ago`
  return `${Math.round(min / 1440)} days ago`
}

export function duration(startIso: string, endIso: string | null): string {
  if (endIso === null) return '—'
  const s = Math.round((Date.parse(endIso) - Date.parse(startIso)) / 1000)
  if (s < 60) return `${s}s`
  return `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, '0')}s`
}

export const dateTime = (iso: string) =>
  new Date(iso).toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })

export function salary(j: Pick<RankedJob, 'salary_min' | 'salary_max' | 'salary_currency'>): string | null {
  if (j.salary_min === null) return null
  const f = new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: j.salary_currency || 'USD',
    maximumFractionDigits: 0,
  })
  return f.format(j.salary_min) + (j.salary_max !== null ? '–' + f.format(j.salary_max) : '')
}
