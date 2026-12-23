import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import type { components } from '../api/schema'
import EmptyRadar from '../components/EmptyRadar'
import FilterPanel from '../components/FilterPanel'
import JobCard from '../components/JobCard'
import Nav from '../components/Nav'
import StaleBadge from '../components/StaleBadge'
import JobDetail from '../components/JobDetail'
import RadarHero from '../components/RadarHero'
import { EMPTY_FILTERS, PAGE_SIZE, activeCount, parseFilters, toApiSearch, toUrlSearch, type Filters } from '../lib/filters'
import { afterHide, afterOpen, afterSave, changeStatus, effectiveStatus, inList, patchStatus, type Overrides } from '../lib/jobStatus'

type RankedJob = components['schemas']['RankedJob']
type JobPage = components['schemas']['JobPage']
type JobDetailData = components['schemas']['JobDetail']
type JobStatus = components['schemas']['JobStatus']
type Status = 'loading' | 'error' | 'ok'
type Loaded = { status: Status; items: RankedJob[] }
type DetailState = { status: 'loading' } | { status: 'error' } | { status: 'ok'; job: JobDetailData }

const WIDE = '(min-width: 1200px)'
const subscribeWide = (cb: () => void) => {
  const mq = matchMedia(WIDE)
  mq.addEventListener('change', cb)
  return () => mq.removeEventListener('change', cb)
}
const useWide = () => useSyncExternalStore(subscribeWide, () => matchMedia(WIDE).matches)

const BTN =
  'inline-flex h-9 cursor-pointer items-center justify-center gap-2 rounded-(--radius) border border-line-strong bg-transparent px-3.5 text-sm leading-none font-medium text-text hover:enabled:border-glow disabled:cursor-default disabled:border-line disabled:text-text-faint'

function getJobs(search: string, signal: AbortSignal): Promise<RankedJob[]> {
  return fetch(`/api/jobs${search}`, { signal })
    .then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      return res.json() as Promise<JobPage>
    })
    .then((page) => page.items)
}

const isAbort = (err: unknown) => err instanceof DOMException && err.name === 'AbortError'

function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms)
    return () => clearTimeout(t)
  }, [value, ms])
  return v
}

export default function HomePage() {
  const [filters, setFilters] = useState<Filters>(() => parseFilters(location.search))
  const [field, setField] = useState<Loaded>({ status: 'loading', items: [] })
  // search tells which request the items belong to; a mismatch with the wanted search means loading
  const [listRes, setList] = useState<Loaded & { search: string | null }>({ search: null, status: 'loading', items: [] })
  const [matchRes, setMatchRes] = useState<ReadonlySet<number> | null>(null)
  const dialogRef = useRef<HTMLDialogElement>(null)
  const headRef = useRef<HTMLDivElement>(null)
  const jobDialogRef = useRef<HTMLDialogElement>(null)
  const closeRef = useRef<HTMLButtonElement>(null)
  const refocusId = useRef<number | null>(null)
  const errorTimer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const [overrides, setOverrides] = useState<Overrides>(new Map())
  const overridesRef = useRef<Overrides>(overrides)
  const [statusError, setStatusError] = useState<string | null>(null)
  const [detailRes, setDetailRes] = useState<{ id: number; state: DetailState } | null>(null)
  const wide = useWide()

  const update = (next: Filters) => {
    setFilters(next)
    history.replaceState(null, '', location.pathname + toUrlSearch(next))
  }

  const flashError = useCallback((msg: string | null) => {
    clearTimeout(errorTimer.current)
    setStatusError(msg)
    if (msg) errorTimer.current = setTimeout(() => setStatusError(null), 5000)
  }, [])
  useEffect(() => () => clearTimeout(errorTimer.current), [])

  const setStatus = useCallback(
    (id: number, next: JobStatus) => {
      void changeStatus(id, next, {
        overrides: () => overridesRef.current,
        setOverrides: (fn) =>
          setOverrides((prev) => {
            const out = fn(prev)
            overridesRef.current = out
            return out
          }),
        patch: patchStatus,
      }).then((ok) => flashError(ok ? null : "Couldn't save this job. Your change was undone."))
    },
    [flashError],
  )

  const [applying, setApplying] = useState(false)
  const markApplied = (id: number) => {
    setApplying(true)
    fetch('/api/applications', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ job_id: id, status: 'applied' } satisfies components['schemas']['ApplicationCreate']),
    })
      .then((res) => {
        // 409: an application already exists, so the job is applied either way
        if (!res.ok && res.status !== 409) throw new Error(`HTTP ${res.status}`)
        setOverrides((prev) => {
          const out = new Map(prev).set(id, 'applied')
          overridesRef.current = out
          return out
        })
        flashError(null)
      })
      .catch(() => flashError('Could not mark as applied. Try again.'))
      .finally(() => setApplying(false))
  }

  const openJob = (id: number) => {
    flashError(null)
    update({ ...filters, job: id })
  }
  const closeJob = () => {
    const id = filters.job
    refocusId.current = id
    update({ ...filters, job: null })
  }

  const active = activeCount(filters)
  const listSearch = useDebounced(toApiSearch(filters))
  const matchSearch = useDebounced(active ? toApiSearch({ ...filters, page: 1 }, 100) : null)

  useEffect(() => {
    const ctrl = new AbortController()
    getJobs('?limit=100', ctrl.signal)
      .then((items) => setField({ status: 'ok', items }))
      .catch((err: unknown) => {
        if (!isAbort(err)) setField({ status: 'error', items: [] })
      })
    return () => ctrl.abort()
  }, [])

  useEffect(() => {
    const ctrl = new AbortController()
    getJobs(listSearch, ctrl.signal)
      .then((items) => setList({ search: listSearch, status: 'ok', items }))
      .catch((err: unknown) => {
        if (!isAbort(err)) setList({ search: listSearch, status: 'error', items: [] })
      })
    return () => ctrl.abort()
  }, [listSearch])

  useEffect(() => {
    if (matchSearch === null) return
    const ctrl = new AbortController()
    getJobs(matchSearch, ctrl.signal)
      .then((items) => setMatchRes(new Set(items.map((j) => j.id))))
      .catch((err: unknown) => {
        if (!isAbort(err)) setMatchRes(null)
      })
    return () => ctrl.abort()
  }, [matchSearch])

  const openId = filters.job
  useEffect(() => {
    if (openId === null) return
    const ctrl = new AbortController()
    fetch(`/api/jobs/${openId}`, { signal: ctrl.signal })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json() as Promise<JobDetailData>
      })
      .then((job) => {
        setDetailRes({ id: openId, state: { status: 'ok', job } })
        const seen = afterOpen(effectiveStatus(job, overridesRef.current))
        if (seen) setStatus(openId, seen)
      })
      .catch((err: unknown) => {
        if (!isAbort(err)) setDetailRes({ id: openId, state: { status: 'error' } })
      })
    return () => ctrl.abort()
  }, [openId, setStatus])

  // Native dialog for the narrow sheet; panel focus on wide; focus return after close.
  useEffect(() => {
    const d = jobDialogRef.current
    const sheet = openId !== null && !wide
    if (d && sheet && !d.open) d.showModal()
    if (d && !sheet && d.open) d.close()
    if (openId !== null && wide) closeRef.current?.focus()
    if (openId === null && refocusId.current !== null) {
      const btn = document.querySelector<HTMLButtonElement>(`[data-job-open="${refocusId.current}"]`)
      ;(btn ?? headRef.current)?.focus()
      refocusId.current = null
    }
  }, [openId, wide])

  useEffect(() => {
    if (openId === null || !wide) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !dialogRef.current?.open) closeJob()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  })

  const goToPage = (page: number) => {
    update({ ...filters, page })
    headRef.current?.scrollIntoView({ block: 'start' })
  }

  const list = listRes.search === listSearch ? listRes : { ...listRes, status: 'loading' as const }
  const matchIds = matchSearch === null ? null : matchRes
  const shown = list.items.filter((j) => inList(j, overrides, filters.status))
  const hiddenIds = useMemo(
    () => new Set(field.items.filter((j) => effectiveStatus(j, overrides) === 'hidden').map((j) => j.id)),
    [field.items, overrides],
  )
  const hasNext = list.items.length >= PAGE_SIZE
  const empty = list.status === 'ok' && shown.length === 0
  const detail: DetailState =
    openId === null || detailRes?.id !== openId ? { status: 'loading' } : detailRes.state
  const detailStatus = detail.status === 'ok' ? effectiveStatus(detail.job, overrides) : null
  const detailProps = {
    state: detail,
    status: detailStatus,
    error: statusError,
    onSave: () => openId !== null && detailStatus && setStatus(openId, afterSave(detailStatus)),
    onHide: () => openId !== null && detailStatus && setStatus(openId, afterHide(detailStatus)),
    onClose: closeJob,
    applying,
    onApplied: () => openId !== null && markApplied(openId),
  }
  const panelOpen = openId !== null && wide

  return (
    <>
      <RadarHero
        jobs={field.items}
        status={field.status}
        query={filters.q}
        onQueryChange={(q) => update({ ...filters, q, page: 1 })}
        matchIds={matchIds}
        hiddenIds={hiddenIds}
        nav={<Nav health={<StaleBadge />} />}
      />
      <main
        className={`mx-auto max-w-[780px] px-4 pt-[72px] pb-[120px] min-[861px]:grid min-[861px]:items-start ${
          panelOpen
            ? 'min-[861px]:grid-cols-[216px_minmax(0,1fr)] min-[1200px]:max-w-[1520px] min-[1200px]:grid-cols-[216px_minmax(0,1fr)_480px] min-[1200px]:gap-8'
            : 'min-[861px]:max-w-[1060px] min-[861px]:grid-cols-[216px_minmax(0,1fr)] min-[861px]:gap-12'
        }`}
      >
        <aside aria-label="Filters" className="sticky top-6 hidden min-[861px]:block">
          <FilterPanel filters={filters} onChange={update} />
        </aside>
        <section>
          <div ref={headRef} tabIndex={-1} className="mb-4 flex items-center justify-between gap-4 min-[861px]:mb-2 min-[861px]:items-baseline">
            <h2 className="text-[15px] leading-none font-semibold text-text-dim">{active ? 'Matches' : 'Best fits'}</h2>
            <span className="font-mono text-xs leading-[1.4] text-text-dim">page {filters.page}</span>
            <button type="button" onClick={() => dialogRef.current?.showModal()} className={`${BTN} min-[861px]:hidden`}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
                <path d="M4 6h16M7 12h10M10 18h4" />
              </svg>
              Filters{active > 0 && ` · ${active}`}
            </button>
          </div>
          <div aria-busy={list.status === 'loading'} className="grid gap-4">
            {list.status === 'loading' && list.items.length === 0 && <p className="text-text-dim">Loading jobs…</p>}
            {list.status === 'error' && <p className="text-text-dim">Could not load jobs. Check that the API is running.</p>}
            {empty && active > 0 && <EmptyRadar onClear={() => update(EMPTY_FILTERS)} />}
            {empty && active === 0 && <p className="text-text-dim">No jobs yet. The next scan will fill the radar.</p>}
            {shown.map((j, i) => (
              <JobCard
                key={j.id}
                job={j}
                index={Math.min(i, 5)}
                status={effectiveStatus(j, overrides)}
                selected={filters.job === j.id}
                onOpen={() => openJob(j.id)}
              />
            ))}
          </div>
          {(list.items.length > 0 || filters.page > 1) && (
            <nav aria-label="Pages" className="mt-6 flex items-center justify-between">
              <button type="button" className={BTN} disabled={filters.page <= 1} onClick={() => goToPage(filters.page - 1)}>
                Previous
              </button>
              <span className="font-mono text-xs leading-[1.4] text-text-dim">page {filters.page}</span>
              <button type="button" className={BTN} disabled={!hasNext} onClick={() => goToPage(filters.page + 1)}>
                Next
              </button>
            </nav>
          )}
        </section>
        {panelOpen && <JobDetail variant="panel" closeRef={closeRef} {...detailProps} />}
      </main>
      <dialog
        ref={jobDialogRef}
        aria-label="Job detail"
        onClose={() => {
          if (!wide && filters.job !== null) closeJob()
        }}
        className="m-0 h-full max-h-none w-full max-w-none inset-0 border-0 bg-surface p-0 text-text open:flex open:flex-col"
      >
        {openId !== null && !wide && <JobDetail variant="sheet" closeRef={closeRef} {...detailProps} />}
      </dialog>
      <dialog
        ref={dialogRef}
        aria-labelledby="sheet-h"
        className="m-0 mt-auto max-h-[85vh] w-full max-w-full flex-col rounded-t-(--radius) border-0 border-t border-line-strong bg-surface p-0 text-text open:flex backdrop:bg-bg/70"
      >
        <div className="flex items-center justify-between border-b border-line px-[18px] py-4">
          <h2 id="sheet-h" className="text-[15px] leading-none font-semibold">
            Filters
          </h2>
          <button
            type="button"
            aria-label="Close filters"
            onClick={() => dialogRef.current?.close()}
            className="grid size-9 cursor-pointer place-items-center rounded-(--radius) border border-line bg-transparent"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
              <path d="M6 6l12 12M18 6 6 18" />
            </svg>
          </button>
        </div>
        <div className="overflow-auto px-[18px] py-5">
          <FilterPanel filters={filters} onChange={update} />
        </div>
        <div className="border-t border-line px-[18px] pt-3 pb-[18px]">
          <button
            type="button"
            onClick={() => dialogRef.current?.close()}
            className="inline-flex h-11 w-full cursor-pointer items-center justify-center rounded-(--radius) border border-glow bg-glow text-sm leading-none font-medium text-bg"
          >
            Show jobs
          </button>
        </div>
      </dialog>
    </>
  )
}
