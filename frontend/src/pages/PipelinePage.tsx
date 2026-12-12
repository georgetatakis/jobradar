import { useEffect, useState } from 'react'
import type { components } from '../api/schema'
import DotRadar from '../components/DotRadar'
import RunStatus from '../components/RunStatus'
import TopBar from '../components/TopBar'
import { ago, dateTime, duration } from '../lib/format'
import { getRuns, isStale, lastSuccess } from '../lib/health'

type Run = components['schemas']['PipelineRunOut']
type State = { status: 'loading' } | { status: 'error' } | { status: 'ok'; runs: Run[] }

const errs = (n: number) => `${n} error${n === 1 ? '' : 's'}`
const H2 = 'mb-3 text-[15px] leading-none font-semibold text-text-dim'
const CODE = 'rounded-(--radius) border border-line bg-surface-2 px-1.5 py-0.5 font-mono text-[13px] leading-none text-text'
const NUM = 'text-right tabular-nums max-[720px]:text-left'

function Health({ runs, now }: { runs: Run[]; now: number }) {
  const last = lastSuccess(runs)
  const stale = isStale(runs, now)
  const finished = last?.finished_at ?? null
  const icon = (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" strokeWidth="1.5" className="flex-none stroke-text" aria-hidden="true">
      {stale ? (
        <>
          <path d="M12 3 2 20h20z" />
          <path d="M12 10v4M12 17v.5" />
        </>
      ) : (
        <>
          <circle cx="12" cy="12" r="9" />
          <path d="m8 12.5 2.7 2.7L16 9.8" />
        </>
      )}
    </svg>
  )
  return (
    <section
      aria-labelledby="health-h"
      role={stale ? 'alert' : undefined}
      className={`grid grid-cols-1 items-center gap-4 rounded-(--radius) border bg-surface px-[18px] py-5 min-[721px]:grid-cols-[120px_1fr] min-[721px]:gap-7 min-[721px]:p-7 ${stale ? 'border-glow' : 'border-line'}`}
    >
      <DotRadar still={stale} className="max-[720px]:size-[72px]" />
      <div>
        <p id="health-h" className="flex items-center gap-2.5 text-[19px] leading-[1.3] font-semibold">
          {icon}
          {stale
            ? finished
              ? `No successful run in ${ago(finished, now).replace(' ago', '')}`
              : 'No successful run yet'
            : 'Worker healthy'}
        </p>
        {last && finished && (
          <p className="mt-2 font-mono text-[13px] leading-[1.4] text-text-dim">
            last successful run <b className="font-normal text-text">{stale ? dateTime(finished) : ago(finished, now)}</b>
            {!stale && ` · ${dateTime(finished)}`} · {last.source}
          </p>
        )}
        <p className="mt-2.5 max-w-[60ch] text-[15px] text-text-dim">
          {stale ? (
            <>
              The worker should run every 6 hours. Check the desktop is awake and the worker is up:{' '}
              <code className={CODE}>docker compose ps worker</code>
            </>
          ) : (
            'The worker runs every 6 hours. This page warns if no run succeeds for 7.'
          )}
        </p>
      </div>
    </section>
  )
}

function Latest({ runs, now }: { runs: Run[]; now: number }) {
  const latest = [...new Map([...runs].reverse().map((r) => [r.source, r])).values()].reverse()
  return (
    <section aria-labelledby="latest-h">
      <h2 id="latest-h" className={H2}>
        Latest run per source
      </h2>
      <div className="grid grid-cols-1 rounded-(--radius) border border-line min-[721px]:grid-cols-[repeat(auto-fit,minmax(220px,1fr))]">
        {latest.map((r) => (
          <div key={r.source} className="grid content-start gap-2 border-t border-line px-[18px] py-4 first:border-t-0 min-[721px]:border-t-0 min-[721px]:border-l min-[721px]:first:border-l-0">
            <p className="flex items-baseline justify-between gap-3">
              <b className="text-[15px] leading-[1.3] font-semibold">{r.source}</b>
              <RunStatus status={r.status} />
            </p>
            <p className="font-mono text-[13px] leading-[1.4] text-text-dim">
              {ago(r.started_at, now)} · {duration(r.started_at, r.finished_at)}
            </p>
            <p className="font-mono text-[13px] leading-[1.4] text-text-dim">
              {r.fetched.toLocaleString()} fetched · {r.inserted.toLocaleString()} new · {r.classified.toLocaleString()} classified
            </p>
            {r.errors > 0 && <p className="font-mono text-[13px] leading-[1.4] text-text">{errs(r.errors)}</p>}
          </div>
        ))}
      </div>
    </section>
  )
}

function Chevron() {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" strokeWidth="1.5" className="flex-none stroke-text-dim transition-transform group-open:rotate-90" aria-hidden="true">
      <path d="m9 6 6 6-6 6" />
    </svg>
  )
}

function RunsTable({ runs, now }: { runs: Run[]; now: number }) {
  const th = 'px-3 pb-2.5 text-left font-sans text-[13px] leading-none font-semibold text-text-dim border-b border-line'
  const thN = `${th} text-right`
  return (
    <section aria-labelledby="runs-h">
      <h2 id="runs-h" className={H2}>
        Recent runs
      </h2>
      <table className="w-full table-fixed border-collapse font-mono text-[13px] leading-[1.4] text-text-dim max-[720px]:block">
        <colgroup className="max-[720px]:hidden">
          <col className="w-[17%]" />
          <col className="w-[14%]" />
          <col className="w-[20%]" />
          <col className="w-[11%]" />
          <col />
          <col />
          <col />
          <col />
        </colgroup>
        <thead className="max-[720px]:hidden">
          <tr>
            <th className={th}>Source</th>
            <th className={th}>Status</th>
            <th className={th}>Started</th>
            <th className={th}>Duration</th>
            <th className={thN}>Fetched</th>
            <th className={thN}>New</th>
            <th className={thN}>Classified</th>
            <th className={thN}>Errors</th>
          </tr>
        </thead>
        <tbody className="max-[720px]:block">
          {runs.flatMap((r) => {
            const row = (
              <tr
                key={r.id}
                className="max-[720px]:grid max-[720px]:grid-cols-3 max-[720px]:gap-x-3 max-[720px]:gap-y-1.5 max-[720px]:pt-3.5 max-[720px]:pb-0"
              >
                <Td className="font-sans text-sm leading-[1.4] font-medium text-text max-[720px]:col-span-2">{r.source}</Td>
                <Td className="max-[720px]:justify-self-end">
                  <RunStatus status={r.status} />
                </Td>
                <Td className="max-[720px]:col-span-2">
                  {dateTime(r.started_at)}
                  <span className="block text-xs text-text-faint">{ago(r.started_at, now)}</span>
                </Td>
                <Td className="max-[720px]:justify-self-end">{duration(r.started_at, r.finished_at)}</Td>
                <Td className={NUM} label="fetched">{r.fetched.toLocaleString()}</Td>
                <Td className={NUM} label="new">{r.inserted.toLocaleString()}</Td>
                <Td className={NUM} label="classified">{r.classified.toLocaleString()}</Td>
                <Td className={`${NUM} max-[720px]:hidden`}>{r.errors}</Td>
              </tr>
            )
            if (!r.error_message) return [row]
            return [
              row,
              <tr key={`${r.id}-e`} className="max-[720px]:block">
                <td colSpan={8} className="border-b border-line px-3 pt-0 pb-3 max-[720px]:px-0">
                  <details className="group">
                    <summary className="inline-flex cursor-pointer list-none items-center gap-1.5 text-text [&::-webkit-details-marker]:hidden">
                      <Chevron />
                      {errs(r.errors)}
                    </summary>
                    <pre className="mt-2 rounded-(--radius) border border-line bg-surface-2 px-3 py-2.5 font-mono text-xs leading-[1.5] whitespace-pre-wrap text-text">
                      {r.error_message}
                    </pre>
                  </details>
                </td>
              </tr>,
            ]
          })}
        </tbody>
      </table>
      <p className="mt-3 font-mono text-xs leading-[1.4] text-text-dim">last {runs.length} runs</p>
    </section>
  )
}

// label shows only in the stacked narrow layout
function Td({ className = '', label, children }: { className?: string; label?: string; children: React.ReactNode }) {
  return (
    <td
      className={`border-b border-line px-3 py-3 align-top max-[720px]:border-0 max-[720px]:p-0 ${className} ${label ? "max-[720px]:before:mr-1 max-[720px]:before:text-text-dim max-[720px]:before:content-[attr(data-l)]" : ''}`}
      data-l={label}
    >
      {children}
    </td>
  )
}

export default function PipelinePage() {
  const [state, setState] = useState<State>({ status: 'loading' })
  const [now] = useState(Date.now)
  useEffect(() => {
    const ctrl = new AbortController()
    getRuns(30, ctrl.signal)
      .then((runs) => setState({ status: 'ok', runs }))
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
          <h1 className="text-2xl leading-tight font-semibold">Pipeline</h1>
          <p className="mt-2 max-w-[65ch] text-text-dim">What the worker collected and classified, newest first.</p>
        </div>
        {state.status === 'loading' && <p className="text-text-dim">Loading runs…</p>}
        {state.status === 'error' && <p className="text-text-dim">Could not load pipeline runs.</p>}
        {state.status === 'ok' && (
          <>
            <Health runs={state.runs} now={now} />
            {state.runs.length === 0 ? (
              <p className="text-text-dim">No runs yet.</p>
            ) : (
              <>
                <Latest runs={state.runs} now={now} />
                <RunsTable runs={state.runs} now={now} />
              </>
            )}
          </>
        )}
      </main>
    </>
  )
}
