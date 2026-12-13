import { describe, expect, it, vi } from 'vitest'
import type { components } from '../api/schema'
import { STATUSES } from './filters'
import { afterHide, afterOpen, afterSave, changeStatus, effectiveStatus, inList, type Overrides } from './jobStatus'

type JobStatus = components['schemas']['JobStatus']

const job = (status: JobStatus, id = 1) => ({ id, status })

function store(initial: [number, JobStatus][] = []) {
  let state: Overrides = new Map(initial)
  return {
    get: () => state,
    deps: (patch: (id: number, s: JobStatus) => Promise<void>) => ({
      overrides: () => state,
      setOverrides: (fn: (prev: Overrides) => Overrides) => {
        state = fn(state)
      },
      patch,
    }),
  }
}

function deferred() {
  let resolve!: () => void
  let reject!: (e: Error) => void
  const promise = new Promise<void>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

describe('effectiveStatus', () => {
  it('uses the override when present, else the job status', () => {
    expect(effectiveStatus(job('new'), new Map())).toBe('new')
    expect(effectiveStatus(job('new'), new Map([[1, 'saved']]))).toBe('saved')
    expect(effectiveStatus(job('new'), new Map([[2, 'saved']]))).toBe('new')
  })
})

describe('inList', () => {
  it.each(STATUSES.map((s) => [s, s !== 'hidden'] as const))('no filter, %s -> %s', (s, want) => {
    expect(inList(job(s), new Map(), null)).toBe(want)
  })

  it('with a filter only that status matches, using the override', () => {
    expect(inList(job('new'), new Map(), 'saved')).toBe(false)
    expect(inList(job('new'), new Map([[1, 'saved']]), 'saved')).toBe(true)
    expect(inList(job('saved'), new Map([[1, 'seen']]), 'saved')).toBe(false)
    expect(inList(job('new'), new Map([[1, 'hidden']]), 'hidden')).toBe(true)
    expect(inList(job('new'), new Map([[1, 'hidden']]), null)).toBe(false)
  })

  it('applied jobs stay in the unfiltered list and match only the applied filter', () => {
    expect(inList(job('applied'), new Map(), null)).toBe(true)
    expect(inList(job('applied'), new Map(), 'applied')).toBe(true)
    expect(inList(job('applied'), new Map(), 'saved')).toBe(false)
    expect(inList(job('saved'), new Map(), 'applied')).toBe(false)
  })
})

describe('transitions', () => {
  it.each([
    ['new', 'saved'],
    ['seen', 'saved'],
    ['hidden', 'saved'],
    ['saved', 'seen'],
  ] as const)('afterSave(%s) = %s', (from, to) => expect(afterSave(from)).toBe(to))

  it.each([
    ['new', 'hidden'],
    ['seen', 'hidden'],
    ['saved', 'hidden'],
    ['hidden', 'seen'],
  ] as const)('afterHide(%s) = %s', (from, to) => expect(afterHide(from)).toBe(to))

  it.each([
    ['new', 'seen'],
    ['seen', null],
    ['saved', null],
    ['hidden', null],
    ['applied', null],
  ] as const)('afterOpen(%s) = %s', (from, to) => expect(afterOpen(from)).toBe(to))
})

describe('changeStatus', () => {
  it('success keeps the override and patches with id and status', async () => {
    const st = store()
    const patch = vi.fn().mockResolvedValue(undefined)
    expect(await changeStatus(1, 'saved', st.deps(patch))).toBe(true)
    expect(patch).toHaveBeenCalledWith(1, 'saved')
    expect(st.get().get(1)).toBe('saved')
  })

  it('applies optimistically before the patch resolves', async () => {
    const st = store()
    const d = deferred()
    const p = changeStatus(1, 'hidden', st.deps(() => d.promise))
    expect(st.get().get(1)).toBe('hidden')
    d.resolve()
    expect(await p).toBe(true)
  })

  it('failure restores the previous override', async () => {
    const st = store([[1, 'seen']])
    const ok = await changeStatus(1, 'saved', st.deps(() => Promise.reject(new Error('boom'))))
    expect(ok).toBe(false)
    expect(st.get().get(1)).toBe('seen')
  })

  it('failure with no previous override removes the key and leaves others', async () => {
    const st = store([[2, 'hidden']])
    const ok = await changeStatus(1, 'saved', st.deps(() => Promise.reject(new Error('boom'))))
    expect(ok).toBe(false)
    expect(st.get().has(1)).toBe(false)
    expect(st.get().get(2)).toBe('hidden')
  })

  it('an earlier failure does not roll back a later change', async () => {
    const st = store()
    const first = deferred()
    const second = deferred()
    const p1 = changeStatus(1, 'saved', st.deps(() => first.promise))
    const p2 = changeStatus(1, 'hidden', st.deps(() => second.promise))
    first.reject(new Error('boom'))
    expect(await p1).toBe(false)
    expect(st.get().get(1)).toBe('hidden')
    second.resolve()
    expect(await p2).toBe(true)
    expect(st.get().get(1)).toBe('hidden')
  })
})
