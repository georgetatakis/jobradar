import type { Ref } from 'react'
import type { components } from '../api/schema'
import { salary, shortDate } from '../lib/format'
import { onNavClick } from '../lib/nav'
import FitRing from './FitRing'

type JobStatus = components['schemas']['JobStatus']
type Detail = components['schemas']['JobDetail']

type State = { status: 'loading' } | { status: 'error' } | { status: 'ok'; job: Detail }

const BTN =
  'inline-flex h-9 cursor-pointer items-center justify-center gap-2 rounded-(--radius) border border-line-strong bg-transparent px-3 text-sm leading-none font-medium text-text no-underline hover:enabled:border-glow aria-pressed:border-glow aria-disabled:cursor-default aria-disabled:border-line aria-disabled:text-text-faint disabled:cursor-default disabled:border-line disabled:text-text-faint'
const ICON_BTN = `${BTN} w-9 border-line p-0`
const SVG = { width: 14, height: 14, viewBox: '0 0 24 24', fill: 'none', strokeWidth: 1.5, className: 'flex-none stroke-current', 'aria-hidden': true } as const

export default function JobDetail({
  variant,
  state,
  status,
  error,
  applying,
  onApplied,
  onSave,
  onHide,
  onClose,
  closeRef,
}: {
  variant: 'panel' | 'sheet'
  state: State
  status: JobStatus | null
  error: string | null
  applying: boolean
  onApplied: () => void
  onSave: () => void
  onHide: () => void
  onClose: () => void
  closeRef?: Ref<HTMLButtonElement>
}) {
  const ok = state.status === 'ok'
  const job = state.status === 'ok' ? state.job : null
  const sheet = variant === 'sheet'
  const btn = sheet ? `${BTN} h-11` : BTN

  const plane = (
    <svg {...SVG}>
      <path d="M21 3 10 14M21 3l-7 18-4-7-7-4z" />
    </svg>
  )
  const note = status === 'applied' && <p className="font-mono text-xs leading-[1.4] text-text-dim">status follows the application</p>

  const actions = (
    <>
      {job ? (
        <a href={job.url} target="_blank" rel="noopener noreferrer" className={btn}>
          <svg {...SVG}>
            <path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6" />
          </svg>
          Open posting
        </a>
      ) : (
        <span aria-disabled="true" className={btn}>
          <svg {...SVG}>
            <path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6" />
          </svg>
          Open posting
        </span>
      )}
      {status === 'applied' ? (
        <a href="/tracker" onClick={onNavClick} className={btn}>
          {plane}
          Applied · in tracker
        </a>
      ) : (
        <button type="button" disabled={!ok || applying} onClick={onApplied} className={btn}>
          {plane}
          {applying ? 'Saving…' : 'I applied'}
        </button>
      )}
      <button type="button" aria-pressed={status === 'saved'} disabled={!ok || status === 'applied'} onClick={onSave} className={btn}>
        <svg {...SVG}>
          <path className={status === 'saved' ? 'fill-current' : ''} d="M6 3h12v18l-6-4-6 4z" />
        </svg>
        {status === 'saved' ? 'Saved' : 'Save'}
      </button>
      <button type="button" disabled={!ok || status === 'applied'} onClick={onHide} className={btn}>
        <svg {...SVG}>
          <path d="M3 3l18 18M10.6 6.1A9.8 9.8 0 0 1 12 6c5 0 9 6 9 6a17 17 0 0 1-2.6 3.1M6.6 6.6C4.3 8.2 3 12 3 12s4 6 9 6a9 9 0 0 0 4.4-1.1" />
        </svg>
        {status === 'hidden' ? 'Unhide' : 'Hide'}
      </button>
    </>
  )

  const close = (
    <button type="button" ref={closeRef} aria-label="Close job detail" onClick={onClose} className={ICON_BTN}>
      <svg {...SVG} width={16} height={16}>
        <path d="M6 6l12 12M18 6 6 18" />
      </svg>
    </button>
  )

  const toast = error && (
    <div role="status" className="mx-4 mt-3 flex items-center gap-2.5 rounded-(--radius) border border-line-strong bg-surface-2 px-3 py-2.5 text-sm">
      <svg {...SVG}>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 8v5M12 16v.5" />
      </svg>
      {error}
    </div>
  )

  const chip = 'rounded-(--radius) border border-line-strong px-2 py-px text-text lowercase'
  const body = (
    <div className={`grid content-start gap-5 overflow-auto px-[18px] pt-5 pb-7 min-[521px]:px-6 min-[521px]:pt-6 min-[521px]:pb-8 ${sheet ? 'flex-1' : ''}`}>
      {job ? (
        <>
          <h1 className="text-[21px] leading-[1.25] font-semibold text-balance min-[521px]:text-2xl">{job.title}</h1>
          <p className="-mt-3 text-text-dim">
            {job.company} · {job.location ?? 'Location not listed'}
          </p>
          <p className="flex flex-wrap items-center gap-x-3.5 gap-y-1.5 font-mono text-[13px] leading-[1.4] text-text-dim">
            {job.workplace_type !== 'unknown' && <span className={chip}>{job.workplace_type}</span>}
            {job.seniority !== 'unknown' && <span className={chip}>{job.seniority}</span>}
            <span>{salary(job) ?? 'Salary not listed'}</span>
            {job.posted_at && <span>posted {shortDate(job.posted_at)}</span>}
          </p>
          <div className="grid grid-cols-[auto_1fr] items-center gap-4 rounded-(--radius) border border-line p-4">
            <FitRing score={job.fit_score} stacked />
            <p className="text-[15px] text-text-dim">
              <b className="mb-1.5 block text-[13px] leading-none font-semibold text-text">Why it fits</b>
              {job.fit_reason ?? 'No fit explanation yet.'}
            </p>
          </div>
          {job.tags && job.tags.length > 0 && (
            <p className="flex flex-wrap gap-x-3 gap-y-1 font-mono text-[13px] leading-[1.4] text-text-dim">
              {job.tags.map((t) => (
                <span key={t}>{t}</span>
              ))}
            </p>
          )}
          <div>
            <h2 className="mb-3 text-[15px] leading-none font-semibold text-text-dim">Description</h2>
            <p className="max-w-[65ch] text-[15px] leading-[1.6] whitespace-pre-line">{job.description_text}</p>
          </div>
        </>
      ) : (
        <p className="text-text-dim">{state.status === 'loading' ? 'Loading job…' : 'Could not load this job.'}</p>
      )}
    </div>
  )

  if (sheet) {
    return (
      <div className="flex h-full flex-col" aria-busy={state.status === 'loading'}>
        <div className="flex items-center gap-2 border-b border-line px-4 py-3">
          <span className="flex-1 text-[15px] leading-none font-semibold text-text-dim">Job</span>
          {close}
        </div>
        {toast}
        {body}
        <div className="grid grid-cols-2 gap-2 border-t border-line px-4 pt-3 pb-4">
          {actions}
          {note && <div className="col-span-full">{note}</div>}
        </div>
      </div>
    )
  }

  return (
    <aside
      aria-label="Job detail"
      aria-busy={state.status === 'loading'}
      className="sticky top-6 flex max-h-[calc(100vh-48px)] flex-col rounded-(--radius) border border-line-strong bg-surface"
    >
      <div className="border-b border-line px-4 py-3">
        <div className="flex items-start gap-2">
          <div className="flex min-w-0 flex-1 flex-wrap gap-2">{actions}</div>
          <div className="flex-none">{close}</div>
        </div>
        {note && <div className="mt-2">{note}</div>}
      </div>
      {toast}
      {body}
    </aside>
  )
}
