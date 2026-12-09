import { describe, expect, it } from 'vitest'
import { blipFor, fitBand, matchesQuery } from './fit'

const R = 100
// jitter is 0.94..1.06 for every id
const jitter = (d: number, base: number) => {
  expect(d).toBeGreaterThanOrEqual(R * base * 0.94)
  expect(d).toBeLessThanOrEqual(R * base * 1.06)
}

describe('fitBand', () => {
  it.each([
    [null, 'weak'],
    [0, 'weak'],
    [39, 'weak'],
    [40, 'mid'],
    [69, 'mid'],
    [70, 'strong'],
    [100, 'strong'],
  ] as const)('%s -> %s', (score, band) => {
    expect(fitBand(score)).toBe(band)
  })
})

describe('blipFor', () => {
  it('80 is a strong filled blip near 0.2R', () => {
    const b = blipFor({ id: 161, fit_score: 80 }, 0, R)
    expect(b.band).toBe('strong')
    expect(b.hollow).toBe(false)
    jitter(b.distance, 0.2)
  })

  it('null is weak, hollow, on the outer ring, smallest', () => {
    const b = blipFor({ id: 5, fit_score: null }, 0, R)
    expect(b.band).toBe('weak')
    expect(b.hollow).toBe(true)
    jitter(b.distance, 1)
    expect(b.size).toBe(1)
    expect(b.size).toBeLessThanOrEqual(blipFor({ id: 5, fit_score: 1 }, 0, R).size)
  })

  it('100 clamps distance at 0.08R', () => {
    jitter(blipFor({ id: 9, fit_score: 100 }, 0, R).distance, 0.08)
  })

  it('score rises: bigger, brighter, closer', () => {
    let prev = blipFor({ id: 3, fit_score: 0 }, 0, R)
    for (let s = 5; s <= 100; s += 5) {
      const b = blipFor({ id: 3, fit_score: s }, 0, R)
      expect(b.size).toBeGreaterThan(prev.size)
      expect(b.baseAlpha).toBeGreaterThan(prev.baseAlpha)
      expect(b.distance).toBeLessThanOrEqual(prev.distance)
      prev = b
    }
  })

  it('angle stays in [0, 2π)', () => {
    for (let i = 0; i < 200; i++) {
      const a = blipFor({ id: i * 13, fit_score: 50 }, i, R).angle
      expect(a).toBeGreaterThanOrEqual(0)
      expect(a).toBeLessThan(Math.PI * 2)
    }
  })
})

describe('matchesQuery', () => {
  const job = { title: 'Backend Engineer', company: 'Supabase', tags: ['python', 'sql'] }
  it.each([
    ['', true],
    ['   ', true],
    ['BACKEND', true],
    ['supa', true],
    ['SQL', true],
    ['  python  ', true],
    ['golang', false],
  ])('%j -> %s', (q, expected) => {
    expect(matchesQuery(job, q)).toBe(expected)
  })

  it('handles null tags', () => {
    expect(matchesQuery({ ...job, tags: null }, 'sql')).toBe(false)
  })
})
