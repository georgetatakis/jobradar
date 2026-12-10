import type { components } from '../api/schema'

type RankedJob = components['schemas']['RankedJob']

export const shortDate = (s: string) =>
  new Date(s).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })

export function salary(j: Pick<RankedJob, 'salary_min' | 'salary_max' | 'salary_currency'>): string | null {
  if (j.salary_min === null) return null
  const f = new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: j.salary_currency || 'USD',
    maximumFractionDigits: 0,
  })
  return f.format(j.salary_min) + (j.salary_max !== null ? '–' + f.format(j.salary_max) : '')
}
