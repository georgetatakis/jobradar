import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { components } from '../api/schema'
import ApplicationPanel from '../components/ApplicationPanel'
import TopBar from '../components/TopBar'
import { shortDate } from '../lib/format'
import { ACTIVE, CLOSED, STATUSES, daysOverdue, dueItems, groupByStatus, localDay, stats } from '../lib/tracker'

type App = components['schemas']['ApplicationOut']
type Status = components['schemas']['ApplicationStatus']
type Open = { mode: 'add' } | { mode: 'edit'; id: number }
type State = { status: 'loading' } | { status: 'error' } | { status: 'ok'; apps: App[] }

const BTN =
  'inline-flex h-9 cursor-pointer items-center justify-center gap-2 rounded-(--radius) border border-line-strong bg-transparent px-3.5 text-sm leading-none font-medium text-text no-underline hover:border-glow max-[720px]:h-11 max-[720px]:flex-1'
const H2 = 'mb-3 flex items-baseline gap-2 text-[15px] leading-none font-semibold text-text-dim'
const SVG = { width: 14, height: 14, viewBox: '0 0 24 24', fill: 'none', strokeWidth: 1.5, className: 'flex-none stroke-current', 'aria-hidden': true } as const
const day = (s: string) => shortDate(`${s}T00:00:00`)

function Card({ app, today, closed, onOpen, onMove }: { app: App; today: string; closed: boolean; onOpen: () => void; onMove: (s: Status) => void }) {
  const over = app.next_step_date !== null && app.next_step_date <= today
  return (
    <article className={`grid gap-1.5 rounded-(--radius) border border-line p-3.5 hover:border-line-strong ${closed ? 'bg-transparent' : 'bg-surface'}`}>
      <p className="font-mono text-[13px] leading-[1.3] text-text-dim">{app.company}</p>
      <h3 className="text-[15px] leading-[1.3] text-balance">
        <button
          type="button"
          onClick={onOpen}
          className={`cursor-pointer border-0 bg-transparent p-0 text-left font-sans text-[15px] leading-[1.3] ${closed ? 'font-medium text-text-dim' : 'font-semibold text-text'}`}
        >
          {app.title}
        </button>
      </h3>
      <p className="font-mono text-xs leading-[1.4] text-text-dim">applied {day(app.applied_on)}</p>
      {app.next_step && (
        <p className="flex gap-1.5 text-[13px] leading-[1.4] text-text">
          <span aria-hidden="true" className="text-text-dim">→</span>
          {app.next_step}
          {app.next_step_date && (
            <b className={`ml-auto font-mono text-xs leading-[1.6] whitespace-nowrap ${over ? 'font-bold text-text' : 'font-normal text-text-dim'}`}>
              {day(app.next_step_date)}
            </b>
          )}
        </p>
      )}
      <div className="mt-1 flex justify-end">
        <div className="relative">
          <select
            aria-label={`Status of ${app.company} application`}
            value={app.status}
            onChange={(e) => onMove(e.target.value as Status)}
            className="h-7 cursor-pointer appearance-none rounded-(--radius) border border-line-strong bg-transparent pr-[26px] pl-2 font-mono text-xs leading-none text-text hover:border-glow"
          >
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <svg width="10" height="6" viewBox="0 0 10 6" fill="none" aria-hidden="true" className="pointer-events-none absolute top-1/2 right-2 -translate-y-1/2 stroke-text-dim">
            <path d="m1 1 4 4 4-4" />
          </svg>
        </div>
      </div>
    </article>
  )
}

export default function TrackerPage() {
  const [state, setState] = useState<State>({ status: 'loading' })
  const [tick, setTick] = useState(0)
  const [open, setOpen] = useState<Open | null>(null)
  const [tab, setTab] = useState<Status>('applied')
  const [moveError, setMoveError] = useState<string | null>(null)
  const errorTimer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const [today] = useState(() => localDay(new Date()))

  const reload = useCallback(() => {
    setState({ status: 'loading' })
    setTick((t) => t + 1)
  }, [])
  const replace = useCallback(
    (app: App) =>
      setState((s) => (s.status === 'ok' ? { status: 'ok', apps: s.apps.some((a) => a.id === app.id) ? s.apps.map((a) => (a.id === app.id ? app : a)) : [app, ...s.apps] } : s)),
    [],
  )

  const remove = useCallback((id: number) => setState((s) => (s.status === 'ok' ? { status: 'ok', apps: s.apps.filter((a) => a.id !== id) } : s)), [])

  useEffect(() => {
    const ctrl = new AbortController()
    // shortcut: one page of 500, page through if the tracker ever holds more
    fetch('/api/applications?limit=500', { signal: ctrl.signal })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json() as Promise<components['schemas']['ApplicationPage']>
      })
      .then((page) => setState({ status: 'ok', apps: page.items }))
      .catch((err: unknown) => {
        if (!(err instanceof DOMException && err.name === 'AbortError')) setState({ status: 'error' })
      })
    return () => ctrl.abort()
  }, [tick])
  useEffect(() => () => clearTimeout(errorTimer.current), [])

  const apps = useMemo(() => (state.status === 'ok' ? state.apps : []), [state])
  const groups = useMemo(() => groupByStatus(apps), [apps])
  const due = useMemo(() => dueItems(apps, today), [apps, today])
  const st = useMemo(() => stats(apps), [apps])

  function move(app: App, status: Status) {
    replace({ ...app, status })
    fetch(`/api/applications/${app.id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json() as Promise<App>
      })
      .then(replace)
      .catch(() => {
        replace(app)
        setMoveError(`Could not move ${app.company}. Try again.`)
        clearTimeout(errorTimer.current)
        errorTimer.current = setTimeout(() => setMoveError(null), 5000)
      })
  }

  function onTabKey(e: React.KeyboardEvent) {
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!d) return
    e.preventDefault()
    const next = STATUSES[(STATUSES.indexOf(tab) + d + STATUSES.length) % STATUSES.length]
    setTab(next)
    document.getElementById(`tab-${next}`)?.focus()
  }

  const column = (s: Status, closed: boolean) => (
    <section key={s} id={`panel-${s}`} role="tabpanel" aria-labelledby={`tab-${s}`} className={`content-start gap-2 border-t pt-3 min-h-[120px] min-[721px]:grid max-[720px]:border-t-0 max-[720px]:pt-0 ${closed ? 'border-line' : 'border-line-strong'} ${tab === s ? 'grid' : 'max-[720px]:hidden'}`}>
      <h3 id={`c-${s}`} className="mb-1 flex justify-between text-[13px] leading-none font-semibold text-text-dim max-[720px]:hidden">
        {s}
        <span className="font-mono text-xs font-normal text-text-faint">{groups[s].length}</span>
      </h3>
      {groups[s].length === 0 && <p className="py-1.5 font-mono text-xs leading-[1.4] text-text-faint">none</p>}
      {groups[s].map((a) => (
        <Card key={a.id} app={a} today={today} closed={closed} onOpen={() => setOpen({ mode: 'edit', id: a.id })} onMove={(next) => move(a, next)} />
      ))}
    </section>
  )

  const count = (list: readonly Status[]) => list.reduce((n, s) => n + groups[s].length, 0)
  const COLS_ACTIVE = 'grid gap-4 min-[721px]:grid-cols-4'
  const COLS_CLOSED = 'grid gap-4 min-[721px]:grid-cols-3'
  const pct = st.responseRate === null ? '—' : `${Math.round(st.responseRate * 100)}%`

  return (
    <>
      <TopBar />
      <main className="mx-auto grid max-w-[1060px] gap-10 px-4 pt-8 pb-24 min-[721px]:gap-12 min-[721px]:px-6 min-[721px]:pt-14 min-[721px]:pb-[120px]">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 tabIndex={-1} className="text-2xl leading-tight font-semibold">Tracker</h1>
            <p className="mt-2 max-w-[65ch] text-text-dim">Every application, where it stands and what comes next.</p>
          </div>
          <div className="flex gap-2 max-[720px]:w-full">
            <button type="button" className={BTN} onClick={() => setOpen({ mode: 'add' })}>
              <svg {...SVG}><path d="M12 5v14M5 12h14" /></svg>
              Add application
            </button>
            <a className={BTN} href="/api/applications/export.csv" download>
              <svg {...SVG}><path d="M12 4v11m-5-5 5 5 5-5M5 20h14" /></svg>
              Export CSV
            </a>
          </div>
        </div>

        {moveError && (
          <p role="status" className="rounded-(--radius) border border-line-strong bg-surface-2 px-3 py-2.5 text-sm">
            {moveError}
          </p>
        )}
        {state.status === 'loading' && <p className="text-text-dim">Loading applications…</p>}
        {state.status === 'error' && (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-text-dim">Could not load applications.</p>
            <button type="button" className={`${BTN} max-[720px]:flex-none`} onClick={reload}>
              Retry
            </button>
          </div>
        )}
        {state.status === 'ok' && (
          <>
            <dl className="grid grid-cols-3 rounded-(--radius) border border-line">
              {[
                ['applications', String(st.total)],
                ['response rate', pct],
                ['interviewing or offer', String(st.interviews)],
              ].map(([label, value]) => (
                <div key={label} className="grid content-start gap-1.5 border-l border-line px-3 py-3.5 first:border-l-0 min-[721px]:px-[18px]">
                  <dt className="order-2 text-[13px] leading-[1.3] text-text-dim">{label}</dt>
                  <dd className="order-1 font-mono text-[13px] leading-[1.4] text-text">{value}</dd>
                </div>
              ))}
            </dl>

            <section aria-labelledby="due-h">
              <h2 id="due-h" className={H2}>
                Due
                {due.length > 0 && <span className="font-mono text-xs font-normal text-text-faint">{due.length}</span>}
              </h2>
              {due.length === 0 ? (
                <p className="font-mono text-[13px] leading-[1.4] text-text-dim">Nothing due. Next steps show here on their date.</p>
              ) : (
                <ul className={`m-0 grid list-none rounded-(--radius) border p-0 ${due.some((a) => (a.next_step_date as string) < today) ? 'border-glow' : 'border-line'}`}>
                  {due.map((a) => {
                    const late = (a.next_step_date as string) < today
                    return (
                      <li key={a.id} className="border-t border-line first:border-t-0">
                        <button
                          type="button"
                          onClick={() => setOpen({ mode: 'edit', id: a.id })}
                          className="grid w-full cursor-pointer grid-cols-[1fr_auto] items-baseline gap-x-3 gap-y-1 border-0 bg-transparent px-3.5 py-3 text-left text-text hover:bg-surface-2 min-[721px]:grid-cols-[112px_1fr_auto] min-[721px]:gap-4 min-[721px]:px-[18px] min-[721px]:py-3.5"
                        >
                          <span className={`inline-flex items-center gap-1.5 font-mono text-[13px] leading-[1.4] ${late ? 'font-bold' : ''}`}>
                            {late ? <svg {...SVG}><path d="M12 3 2 20h20z" /><path d="M12 10v4M12 17v.5" /></svg> : <svg {...SVG}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>}
                            {late ? `${daysOverdue(a.next_step_date as string, today)} d overdue` : 'today'}
                          </span>
                          <span className="font-mono text-[13px] leading-[1.4] text-text-dim max-[720px]:col-start-2 max-[720px]:row-start-1 min-[721px]:order-3 min-[721px]:text-right">{a.company}</span>
                          <span className="text-[15px] leading-[1.4] font-medium max-[720px]:col-span-2 max-[720px]:row-start-2 min-[721px]:order-2">{a.next_step}</span>
                        </button>
                      </li>
                    )
                  })}
                </ul>
              )}
            </section>

            <div>
              {apps.length === 0 && <p className="mb-6 text-text-dim">No applications yet. Press "I applied" on a job, or add one here.</p>}
              <div role="tablist" aria-label="Status" className="mb-3 flex flex-wrap gap-x-0.5 gap-y-1 min-[721px]:hidden">
                {STATUSES.map((s) => (
                  <button
                    key={s}
                    id={`tab-${s}`}
                    type="button"
                    role="tab"
                    aria-controls={`panel-${s}`}
                    aria-selected={tab === s}
                    tabIndex={tab === s ? 0 : -1}
                    onClick={() => setTab(s)}
                    onKeyDown={onTabKey}
                    className={`h-[30px] cursor-pointer rounded-(--radius) border bg-transparent px-2.5 font-mono text-[13px] leading-none ${tab === s ? 'border-line-strong text-text' : 'border-transparent text-text-dim'}`}
                  >
                    {s} <span className="text-text-faint">{groups[s].length}</span>
                  </button>
                ))}
              </div>
              <div className="grid gap-12 max-[720px]:gap-0">
                <section aria-labelledby="active-h">
                  <h2 id="active-h" className={`${H2} max-[720px]:hidden`}>
                    Active <span className="font-mono text-xs font-normal text-text-faint">{count(ACTIVE)}</span>
                  </h2>
                  <div className={COLS_ACTIVE}>{ACTIVE.map((s) => column(s, false))}</div>
                </section>
                <section aria-labelledby="closed-h">
                  <h2 id="closed-h" className={`${H2} max-[720px]:hidden`}>
                    Closed <span className="font-mono text-xs font-normal text-text-faint">{count(CLOSED)}</span>
                  </h2>
                  <div className={COLS_CLOSED}>{CLOSED.map((s) => column(s, true))}</div>
                </section>
              </div>
            </div>
          </>
        )}
        {open && <ApplicationPanel key={open.mode === 'edit' ? open.id : 'add'} open={open} replace={replace} onDeleted={remove} onClose={() => setOpen(null)} />}
      </main>
    </>
  )
}
