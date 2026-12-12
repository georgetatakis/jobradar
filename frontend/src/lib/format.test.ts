import { describe, expect, it } from 'vitest'
import { ago, duration } from './format'

const now = Date.parse('2026-12-10T12:00:00Z')
const before = (min: number) => new Date(now - min * 60_000).toISOString()

describe('ago', () => {
  it.each([
    [0, 'just now'],
    [5, '5 min ago'],
    [59, '59 min ago'],
    [120, '2 h ago'],
    [47 * 60, '47 h ago'],
    [72 * 60, '3 days ago'],
  ])('%i min', (min, out) => expect(ago(before(min), now)).toBe(out))
})

describe('duration', () => {
  const t = '2026-12-10T12:00:00Z'
  it.each([
    ['2026-12-10T12:00:42Z', '42s'],
    ['2026-12-10T12:03:05Z', '3m 05s'],
    [null, '—'],
  ])('%s', (end, out) => expect(duration(t, end)).toBe(out))
})
