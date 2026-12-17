import { describe, expect, it } from 'vitest'
import type { components } from '../api/schema'
import { ACTIVE, CLOSED, STATUSES, dueItems, daysOverdue, groupByStatus, localDay, stats, toPatch, type FormValues } from './tracker'

type App = components['schemas']['ApplicationOut']

const app = (id: number, over: Partial<App> = {}): App =>
  ({
    id,
    job_id: null,
    company: 'Acme',
    title: 'Backend Dev',
    status: 'applied',
    applied_on: '2026-12-01',
    next_step_date: null,
    ...over,
  }) as unknown as App

describe('STATUSES', () => {
  it('splits into active and closed', () => {
    expect(ACTIVE).toEqual(['applied', 'screening', 'interviewing', 'offer'])
    expect(CLOSED).toEqual(['rejected', 'withdrawn', 'ghosted'])
    expect([...ACTIVE, ...CLOSED]).toEqual([...STATUSES])
  })
})

describe('groupByStatus', () => {
  it('has every status key, empty included', () => {
    const g = groupByStatus([])
    expect(Object.keys(g)).toEqual([...STATUSES])
    for (const s of STATUSES) expect(g[s]).toEqual([])
  })
  it('sorts by applied_on desc then id desc', () => {
    const a = app(1, { applied_on: '2026-12-01' })
    const b = app(2, { applied_on: '2026-12-05' })
    const c = app(3, { applied_on: '2026-12-05' })
    const d = app(4, { status: 'offer' })
    const g = groupByStatus([a, b, c, d])
    expect(g.applied.map((x) => x.id)).toEqual([3, 2, 1])
    expect(g.offer).toEqual([d])
  })
})

describe('dueItems', () => {
  const today = '2026-12-10'
  it('includes today and overdue, oldest first, ties by id', () => {
    const apps = [
      app(3, { next_step_date: '2026-12-10' }),
      app(2, { next_step_date: '2026-12-08' }),
      app(1, { next_step_date: '2026-12-08' }),
    ]
    expect(dueItems(apps, today).map((a) => a.id)).toEqual([1, 2, 3])
  })
  it('excludes future, null dates and closed statuses', () => {
    const apps = [
      app(1, { next_step_date: '2026-12-11' }),
      app(2),
      app(3, { status: 'rejected', next_step_date: '2026-12-01' }),
      app(4, { status: 'ghosted', next_step_date: '2026-12-01' }),
      app(5, { status: 'interviewing', next_step_date: '2026-12-01' }),
    ]
    expect(dueItems(apps, today).map((a) => a.id)).toEqual([5])
  })
})

describe('localDay', () => {
  it('uses local calendar components', () => {
    expect(localDay(new Date(2026, 0, 5, 23, 59))).toBe('2026-01-05')
    expect(localDay(new Date(2026, 11, 31, 0, 0))).toBe('2026-12-31')
  })
})

describe('daysOverdue', () => {
  it('counts days, 0 for today', () => {
    expect(daysOverdue('2026-12-10', '2026-12-10')).toBe(0)
    expect(daysOverdue('2026-12-07', '2026-12-10')).toBe(3)
    expect(daysOverdue('2026-02-27', '2026-03-02')).toBe(3)
  })
})

describe('stats', () => {
  it('handles empty', () => {
    expect(stats([])).toEqual({ total: 0, responseRate: null, interviews: 0 })
  })
  it('computes rate and interviews', () => {
    const apps = [
      app(1),
      app(2, { status: 'screening' }),
      app(3, { status: 'interviewing' }),
      app(4, { status: 'offer' }),
      app(5, { status: 'rejected' }),
      app(6, { status: 'ghosted' }),
      app(7, { status: 'withdrawn' }),
      app(8),
    ]
    expect(stats(apps)).toEqual({ total: 8, responseRate: 0.5, interviews: 2 })
  })
})

describe('toPatch', () => {
  const orig = app(1, { url: null, location: 'Remote', notes: 'hi', salary_asked: 50000, salary_currency: 'EUR' })
  const form = (over: Partial<FormValues> = {}): FormValues => ({
    company: 'Acme', title: 'Backend Dev', url: '', location: 'Remote', status: 'applied', applied_on: '2026-12-01',
    salary_asked: '50000', salary_currency: 'EUR', contact_name: '', next_step: '', next_step_date: '', notes: 'hi', cover_letter: '',
    ...over,
  })

  it('is empty when nothing changed', () => expect(toPatch(orig, form())).toEqual({}))
  it('sends null for a cleared field', () => expect(toPatch(orig, form({ notes: '  ' }))).toEqual({ notes: null }))
  it('parses salary and uppercases currency', () =>
    expect(toPatch(orig, form({ salary_asked: '60000', salary_currency: 'usd' }))).toEqual({ salary_asked: 60000, salary_currency: 'USD' }))
  it('leaves out an invalid salary', () => expect(toPatch(orig, form({ salary_asked: '5k' }))).toEqual({}))
  it('omits job fields for job-linked applications', () =>
    expect(toPatch({ ...orig, job_id: 9 }, form({ company: 'Other', status: 'offer' }))).toEqual({ status: 'offer' }))
  it('includes job fields for manual applications', () =>
    expect(toPatch(orig, form({ company: 'Other' }))).toEqual({ company: 'Other' }))
})
