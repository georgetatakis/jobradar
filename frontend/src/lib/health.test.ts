import { describe, expect, it } from 'vitest'
import type { components } from '../api/schema'
import { STALE_HOURS, isStale, lastSuccess } from './health'

type Run = components['schemas']['PipelineRunOut']

const now = Date.parse('2026-12-10T12:00:00Z')
const MIN = 60_000
const HOUR = 60 * MIN

const run = (status: Run['status'], agoMs: number | null, id = 1): Run =>
  ({
    id,
    status,
    started_at: new Date(now - (agoMs ?? 0) - MIN).toISOString(),
    finished_at: agoMs === null ? null : new Date(now - agoMs).toISOString(),
  }) as unknown as Run

describe('isStale', () => {
  it.each([
    ['no runs', [], true],
    ['only failed/running', [run('failed', HOUR), run('running', null, 2)], true],
    ['success 6h59m ago', [run('success', 7 * HOUR - MIN)], false],
    ['exactly 7h', [run('success', STALE_HOURS * HOUR)], false],
    ['7h + 1min', [run('success', 7 * HOUR + MIN)], true],
    ['partial 1h ago', [run('partial', HOUR)], false],
    ['success without finished_at', [run('success', null)], true],
  ])('%s', (_n, runs, stale) => expect(isStale(runs, now)).toBe(stale))
})

describe('lastSuccess', () => {
  it('picks the latest finished_at regardless of order', () => {
    const newest = run('partial', HOUR, 2)
    const runs = [run('success', 3 * HOUR, 1), newest, run('success', 5 * HOUR, 3), run('failed', MIN, 4)]
    expect(lastSuccess(runs)).toBe(newest)
  })
  it('returns null when nothing qualifies', () => {
    expect(lastSuccess([run('failed', HOUR)])).toBeNull()
  })
})
