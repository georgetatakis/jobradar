import { useEffect, useRef, useState } from 'react'
import type { components } from './api/schema'
import EmptyRadar from './components/EmptyRadar'
import FilterPanel from './components/FilterPanel'
import JobCard from './components/JobCard'
import RadarHero from './components/RadarHero'
import { EMPTY_FILTERS, PAGE_SIZE, activeCount, parseFilters, toApiSearch, toUrlSearch, type Filters } from './lib/filters'

type RankedJob = components['schemas']['RankedJob']
type JobPage = components['schemas']['JobPage']
type Status = 'loading' | 'error' | 'ok'
type Loaded = { status: Status; items: RankedJob[] }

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

export default function App() {
  const [filters, setFilters] = useState<Filters>(() => parseFilters(location.search))
  const [field, setField] = useState<Loaded>({ status: 'loading', items: [] })
  // search tells which request the items belong to; a mismatch with the wanted search means loading
  const [listRes, setList] = useState<Loaded & { search: string | null }>({ search: null, status: 'loading', items: [] })
  const [matchRes, setMatchRes] = useState<ReadonlySet<number> | null>(null)
  const dialogRef = useRef<HTMLDialogElement>(null)
  const headRef = useRef<HTMLDivElement>(null)

  const update = (next: Filters) => {
    setFilters(next)
    history.replaceState(null, '', location.pathname + toUrlSearch(next))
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

  const goToPage = (page: number) => {
    update({ ...filters, page })
    headRef.current?.scrollIntoView({ block: 'start' })
  }

  const list = listRes.search === listSearch ? listRes : { ...listRes, status: 'loading' as const }
  const matchIds = matchSearch === null ? null : matchRes
  const hasNext = list.items.length >= PAGE_SIZE
  const empty = list.status === 'ok' && list.items.length === 0

  return (
    <>
      <RadarHero
        jobs={field.items}
        status={field.status}
        query={filters.q}
        onQueryChange={(q) => update({ ...filters, q, page: 1 })}
        matchIds={matchIds}
      />
      <main className="mx-auto max-w-[780px] px-4 pt-[72px] pb-[120px] min-[861px]:grid min-[861px]:max-w-[1060px] min-[861px]:grid-cols-[216px_minmax(0,1fr)] min-[861px]:items-start min-[861px]:gap-12">
        <aside aria-label="Filters" className="sticky top-6 hidden min-[861px]:block">
          <FilterPanel filters={filters} onChange={update} />
        </aside>
        <section>
          <div ref={headRef} className="mb-4 flex items-center justify-between gap-4 min-[861px]:mb-2 min-[861px]:items-baseline">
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
            {list.items.map((j, i) => (
              <JobCard key={j.id} job={j} index={Math.min(i, 5)} />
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
      </main>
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
