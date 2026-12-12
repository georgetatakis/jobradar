import type { components } from '../api/schema'

type PipelineRunOut = components['schemas']['PipelineRunOut']

export const STALE_HOURS = 7

export function lastSuccess(runs: readonly PipelineRunOut[]): PipelineRunOut | null {
  let best: PipelineRunOut | null = null
  for (const r of runs) {
    if ((r.status !== 'success' && r.status !== 'partial') || r.finished_at === null) continue
    if (best === null || Date.parse(r.finished_at) > Date.parse(best.finished_at as string)) best = r
  }
  return best
}

export function isStale(runs: readonly PipelineRunOut[], now: number): boolean {
  const last = lastSuccess(runs)
  return last === null || now - Date.parse(last.finished_at as string) > STALE_HOURS * 3600_000
}

export async function getRuns(limit: number, signal?: AbortSignal): Promise<PipelineRunOut[]> {
  const res = await fetch(`/api/pipeline/runs?limit=${limit}`, { signal })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}
