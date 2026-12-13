import type { components } from '../api/schema'

type Seniority = components['schemas']['Seniority']
type WorkplaceType = components['schemas']['WorkplaceType']
type JobStatus = components['schemas']['JobStatus']

// Record<T, 0> makes tsc reject a missing or unknown value; key order is the canonical order.
const values = <T extends string>(r: Record<T, 0>) => Object.keys(r) as T[]

export const SENIORITIES: readonly Seniority[] = values<Seniority>({ intern: 0, entry: 0, mid: 0, senior: 0, unknown: 0 })
export const WORKPLACES: readonly WorkplaceType[] = values<WorkplaceType>({ remote: 0, hybrid: 0, onsite: 0, unknown: 0 })
export const STATUSES: readonly JobStatus[] = values<JobStatus>({ new: 0, saved: 0, seen: 0, applied: 0, hidden: 0 })

export const PAGE_SIZE = 25

export interface Filters {
  q: string
  seniority: Seniority[]
  workplace: WorkplaceType[]
  status: JobStatus | null
  minFit: number | null
  minSalary: number | null
  page: number
  job: number | null // open job in the detail panel; URL only, not an API filter
}

export const EMPTY_FILTERS: Filters = {
  q: '',
  seniority: [],
  workplace: [],
  status: null,
  minFit: null,
  minSalary: null,
  page: 1,
  job: null,
}

const pick = <T extends string>(all: readonly T[], got: string[]) => all.filter((v) => got.includes(v))

// Whole non-negative number or null; 0 means "not set".
const whole = (v: string | null, max: number) => {
  if (v === null || !/^\d+$/.test(v)) return null
  const n = Number(v)
  return n > 0 && n <= max ? n : null
}

export function parseFilters(search: string): Filters {
  const p = new URLSearchParams(search)
  const status = p.get('status')
  return {
    q: (p.get('q') ?? '').trim().slice(0, 200).trim(),
    seniority: pick(SENIORITIES, p.getAll('seniority')),
    workplace: pick(WORKPLACES, p.getAll('workplace')),
    status: STATUSES.find((s) => s === status) ?? null,
    minFit: whole(p.get('min_fit'), 100),
    minSalary: whole(p.get('min_salary'), Number.MAX_SAFE_INTEGER),
    page: whole(p.get('page'), Number.MAX_SAFE_INTEGER) ?? 1,
    job: whole(p.get('job'), Number.MAX_SAFE_INTEGER),
  }
}

function filterParams(f: Filters) {
  const p = new URLSearchParams()
  if (f.q.trim()) p.set('q', f.q.trim())
  f.seniority.forEach((s) => p.append('seniority', s))
  f.workplace.forEach((w) => p.append('workplace', w))
  if (f.status) p.set('status', f.status)
  if (f.minFit !== null) p.set('min_fit', String(f.minFit))
  if (f.minSalary !== null) p.set('min_salary', String(f.minSalary))
  return p
}

export function toUrlSearch(f: Filters): string {
  const p = filterParams(f)
  if (f.page > 1) p.set('page', String(f.page))
  if (f.job !== null) p.set('job', String(f.job))
  const s = p.toString()
  return s ? `?${s}` : ''
}

export function toApiSearch(f: Filters, limit = PAGE_SIZE): string {
  const p = filterParams(f)
  p.set('limit', String(limit))
  p.set('offset', String((f.page - 1) * limit))
  return `?${p.toString()}`
}

export function activeCount(f: Filters): number {
  return [f.q.trim(), f.seniority.length, f.workplace.length, f.status, f.minFit, f.minSalary].filter(Boolean).length
}
