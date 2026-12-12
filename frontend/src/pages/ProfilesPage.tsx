import { useEffect, useState } from 'react'
import type { components } from '../api/schema'
import TopBar from '../components/TopBar'
import { dateTime } from '../lib/format'

type Profile = components['schemas']['SearchProfileOut']
type State = { status: 'loading' } | { status: 'error' } | { status: 'ok'; items: Profile[] }

const CHIP = 'rounded-(--radius) border px-2 py-px font-mono text-[13px] leading-normal'
const NOTE = 'mt-0.5 block text-xs text-text-dim'

function Badge({ active }: { active: boolean }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-text">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" strokeWidth="1.5" className="flex-none stroke-current" aria-hidden="true">
        <circle cx="12" cy="12" r="9" />
        <path d={active ? 'm8 12.5 2.7 2.7L16 9.8' : 'm9 9 6 6M15 9l-6 6'} />
      </svg>
      {active ? 'active' : 'paused'}
    </span>
  )
}

function Row({ term, count, dim, children }: { term: string; count?: number; dim?: boolean; children: React.ReactNode }) {
  return (
    <>
      <dt className={`text-[13px] leading-normal font-semibold max-[720px]:mt-3 max-[720px]:first:mt-0 text-text-dim`}>
        {term}
        {count !== undefined && <span className="font-normal text-text-faint"> · {count}</span>}
      </dt>
      <dd className={`m-0 font-mono text-[13px] leading-normal ${dim ? 'text-text-dim' : 'text-text'}`}>{children}</dd>
    </>
  )
}

const list = (a: string[]) => (a.length ? a.join(', ') : 'any')

function ProfileCard({ p }: { p: Profile }) {
  const hid = `profile-${p.id}`
  const regions = p.regions?.length ? p.regions.map((r) => r.toUpperCase()).join(', ') : 'any'
  const words = (a: string[], cls: string) => (
    <span className="flex flex-wrap gap-1.5">
      {a.map((k) => (
        <span key={k} className={`${CHIP} ${cls}`}>
          {k}
        </span>
      ))}
    </span>
  )
  const unapplied = (v: string) => (
    <>
      {v}
      <span className={NOTE}>not applied by the prefilter yet</span>
    </>
  )
  return (
    <article aria-labelledby={hid} className="rounded-(--radius) border border-line bg-surface p-[18px] min-[721px]:p-6">
      <header className="flex items-baseline justify-between gap-4 border-b border-line pb-4">
        <h2 id={hid} className="font-mono text-[19px] leading-[1.3] font-semibold">
          {p.name}
        </h2>
        <Badge active={p.active} />
      </header>
      <dl className="m-0 grid grid-cols-1 gap-x-6 gap-y-1.5 pt-5 min-[721px]:grid-cols-[160px_1fr] min-[721px]:gap-y-[18px]">
        <Row term="Title has any of" count={p.keywords.length}>
          {words(p.keywords, 'border-line-strong text-text')}
        </Row>
        <Row term="Skips titles with" count={p.exclude_keywords.length}>
          {words(p.exclude_keywords, 'border-line text-text-dim')}
        </Row>
        <Row term="Regions">{regions}</Row>
        <Row term="Experience asked">
          {p.max_years_experience === null ? 'any' : `up to ${p.max_years_experience} years`}
        </Row>
        <Row term="Seniority" dim>
          {unapplied(list(p.seniority))}
        </Row>
        <Row term="Workplace" dim>
          {unapplied(list(p.workplace))}
        </Row>
        <Row term="Minimum salary" dim>
          {unapplied(p.min_salary === null ? 'any' : '$' + p.min_salary.toLocaleString())}
        </Row>
      </dl>
      <p className="mt-5 font-mono text-xs leading-[1.4] text-text-faint">synced {dateTime(p.updated_at)}</p>
    </article>
  )
}

export default function ProfilesPage() {
  const [state, setState] = useState<State>({ status: 'loading' })
  useEffect(() => {
    const ctrl = new AbortController()
    fetch('/api/search-profiles', { signal: ctrl.signal })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json() as Promise<Profile[]>
      })
      .then((items) => setState({ status: 'ok', items }))
      .catch((err: unknown) => {
        if (!(err instanceof DOMException && err.name === 'AbortError')) setState({ status: 'error' })
      })
    return () => ctrl.abort()
  }, [])
  return (
    <>
      <TopBar />
      <main className="mx-auto grid max-w-[1060px] gap-10 px-4 pt-8 pb-24 min-[721px]:gap-12 min-[721px]:px-6 min-[721px]:pt-14 min-[721px]:pb-[120px]">
        <div>
          <h1 className="text-2xl leading-tight font-semibold">Search profiles</h1>
          <p className="mt-2 max-w-[65ch] text-text-dim">
            What the pipeline keeps from each scan. Read-only here: profiles live in{' '}
            <code className="font-mono text-[13px] text-text">config/search_profiles.yaml</code> and sync on every run.
          </p>
        </div>
        {state.status === 'loading' && <p className="text-text-dim">Loading profiles…</p>}
        {state.status === 'error' && <p className="text-text-dim">Could not load search profiles.</p>}
        {state.status === 'ok' && state.items.length === 0 && <p className="text-text-dim">No search profiles.</p>}
        {state.status === 'ok' && state.items.map((p) => <ProfileCard key={p.id} p={p} />)}
      </main>
    </>
  )
}
