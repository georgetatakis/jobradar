import type { components } from '../api/schema'

type JobStatus = components['schemas']['JobStatus']

// Client-side status changes layered over fetched data.
export type Overrides = ReadonlyMap<number, JobStatus>

export const effectiveStatus = (job: { id: number; status: JobStatus }, overrides: Overrides): JobStatus =>
  overrides.get(job.id) ?? job.status

// Mirrors the API: no status filter hides 'hidden' jobs; a filter shows only that status.
export function inList(job: { id: number; status: JobStatus }, overrides: Overrides, statusFilter: JobStatus | null): boolean {
  const s = effectiveStatus(job, overrides)
  return statusFilter === null ? s !== 'hidden' : s === statusFilter
}

export const afterSave = (s: JobStatus): JobStatus => (s === 'saved' ? 'seen' : 'saved')
export const afterHide = (s: JobStatus): JobStatus => (s === 'hidden' ? 'seen' : 'hidden')
// Opening only promotes new -> seen; never downgrade saved/hidden.
export const afterOpen = (s: JobStatus): JobStatus | null => (s === 'new' ? 'seen' : null)

export interface ChangeDeps {
  overrides: () => Overrides
  setOverrides: (fn: (prev: Overrides) => Overrides) => void
  patch: (id: number, status: JobStatus) => Promise<void>
}

// Latest change token per job id, so a failed earlier call cannot roll back a later one.
const latest = new Map<number, number>()
let counter = 0

export async function changeStatus(id: number, next: JobStatus, deps: ChangeDeps): Promise<boolean> {
  const had = deps.overrides().has(id)
  const prev = deps.overrides().get(id)
  const token = ++counter
  latest.set(id, token)
  deps.setOverrides((m) => new Map(m).set(id, next))
  try {
    await deps.patch(id, next)
    return true
  } catch {
    if (latest.get(id) === token) {
      deps.setOverrides((m) => {
        const copy = new Map(m)
        if (had && prev !== undefined) copy.set(id, prev)
        else copy.delete(id)
        return copy
      })
    }
    return false
  }
}

export async function patchStatus(id: number, status: JobStatus): Promise<void> {
  const res = await fetch('/api/jobs/' + id, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  })
  if (!res.ok) throw new Error(`PATCH /api/jobs/${id} failed: ${res.status}`)
}
