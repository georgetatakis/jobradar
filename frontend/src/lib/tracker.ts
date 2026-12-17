import type { components } from '../api/schema'

type ApplicationOut = components['schemas']['ApplicationOut']
type ApplicationStatus = components['schemas']['ApplicationStatus']
type ApplicationUpdate = components['schemas']['ApplicationUpdate']

export const STATUSES: readonly ApplicationStatus[] = [
  'applied',
  'screening',
  'interviewing',
  'offer',
  'rejected',
  'withdrawn',
  'ghosted',
]
export const ACTIVE: readonly ApplicationStatus[] = STATUSES.slice(0, 4)
export const CLOSED: readonly ApplicationStatus[] = STATUSES.slice(4)

export function groupByStatus(apps: readonly ApplicationOut[]): Record<ApplicationStatus, ApplicationOut[]> {
  const out = Object.fromEntries(STATUSES.map((s) => [s, [] as ApplicationOut[]])) as Record<
    ApplicationStatus,
    ApplicationOut[]
  >
  for (const a of apps) out[a.status].push(a)
  for (const s of STATUSES) {
    out[s].sort((a, b) => b.applied_on.localeCompare(a.applied_on) || b.id - a.id)
  }
  return out
}

export function localDay(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function dueItems(apps: readonly ApplicationOut[], today: string): ApplicationOut[] {
  return apps
    .filter((a) => a.next_step_date !== null && a.next_step_date <= today && ACTIVE.includes(a.status))
    .sort((a, b) => (a.next_step_date as string).localeCompare(b.next_step_date as string) || a.id - b.id)
}

export function daysOverdue(date: string, today: string): number {
  return Math.round((Date.parse(today) - Date.parse(date)) / 86_400_000)
}

export function stats(apps: readonly ApplicationOut[]): {
  total: number
  responseRate: number | null
  interviews: number
} {
  const total = apps.length
  // shortcut: computed from current status only, so an app withdrawn after a screen is not counted; use application_events if that matters.
  const responded = apps.filter((a) => ['screening', 'interviewing', 'offer', 'rejected'].includes(a.status)).length
  const interviews = apps.filter((a) => a.status === 'interviewing' || a.status === 'offer').length
  return { total, responseRate: total === 0 ? null : responded / total, interviews }
}

export type FormValues = Record<
  | 'company' | 'title' | 'url' | 'location' | 'status' | 'applied_on' | 'salary_asked' | 'salary_currency'
  | 'contact_name' | 'next_step' | 'next_step_date' | 'notes' | 'cover_letter',
  string
>

const JOB_FIELDS = ['company', 'title', 'url', 'location'] as const
const NULLABLE = ['url', 'location', 'salary_currency', 'contact_name', 'next_step', 'next_step_date', 'notes', 'cover_letter'] as const

/** Only the fields the user changed. An unparseable salary is left out; the form shows its own message. */
export function toPatch(original: ApplicationOut, form: FormValues): ApplicationUpdate {
  const out: Record<string, string | number | null> = {}
  const text = (k: keyof FormValues, was: string) => {
    const v = k === 'salary_currency' ? form[k].trim().toUpperCase() : form[k].trim()
    if (v === was) return
    if (v !== '') out[k] = v
    else if ((NULLABLE as readonly string[]).includes(k)) out[k] = null
  }
  for (const k of JOB_FIELDS) if (original.job_id === null) text(k, original[k] ?? '')
  for (const k of ['status', 'applied_on', 'salary_currency', 'contact_name', 'next_step', 'next_step_date', 'notes', 'cover_letter'] as const) {
    text(k, original[k] ?? '')
  }
  const sal = form.salary_asked.trim()
  if (sal === '') {
    if (original.salary_asked !== null) out.salary_asked = null
  } else if (/^\d+$/.test(sal) && Number(sal) !== original.salary_asked) out.salary_asked = Number(sal)
  return out as ApplicationUpdate
}
