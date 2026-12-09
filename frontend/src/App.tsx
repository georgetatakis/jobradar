import { useEffect, useState } from 'react'
import type { components } from './api/schema'
import JobCard from './components/JobCard'
import { matchesQuery } from './lib/fit'
import RadarHero from './components/RadarHero'

type RankedJob = components['schemas']['RankedJob']
type JobPage = components['schemas']['JobPage']
type State = { status: 'loading' } | { status: 'error' } | { status: 'ok'; jobs: RankedJob[] }

export default function App() {
  const [state, setState] = useState<State>({ status: 'loading' })
  const [query, setQuery] = useState('')

  useEffect(() => {
    const ctrl = new AbortController()
    fetch('/api/jobs?limit=100', { signal: ctrl.signal })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json() as Promise<JobPage>
      })
      .then((page) => setState({ status: 'ok', jobs: page.items }))
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return
        setState({ status: 'error' })
      })
    return () => ctrl.abort()
  }, [])

  const jobs = state.status === 'ok' ? state.jobs : []
  const q = query.trim().toLowerCase()
  const shown = jobs.filter((j) => matchesQuery(j, q)).slice(0, 3)

  return (
    <>
      <RadarHero jobs={jobs} status={state.status} query={query} onQueryChange={setQuery} />
      <main className="mx-auto grid max-w-[780px] gap-4 px-4 pt-[72px] pb-[120px]">
        <h2 className="mb-2 text-[15px] leading-none font-semibold text-text-dim">
          {q ? 'Matches' : 'Best fits'}
        </h2>
        {state.status === 'ok' && jobs.length === 0 && (
          <p className="text-text-dim">No jobs yet. The next scan will fill the radar.</p>
        )}
        {state.status === 'ok' && jobs.length > 0 && shown.length === 0 && (
          <p className="text-text-dim">No jobs match “{query.trim()}”.</p>
        )}
        {shown.map((j, i) => (
          <JobCard key={j.id} job={j} index={i} />
        ))}
      </main>
    </>
  )
}
