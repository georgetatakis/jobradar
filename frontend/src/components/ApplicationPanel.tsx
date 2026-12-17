import { useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import type { components } from '../api/schema'
import { dateTime } from '../lib/format'
import { STATUSES, localDay, toPatch } from '../lib/tracker'
import type { FormValues } from '../lib/tracker'

type App = components['schemas']['ApplicationOut']
type Detail = components['schemas']['ApplicationDetail']
type Create = components['schemas']['ApplicationCreate']
type Open = { mode: 'add' } | { mode: 'edit'; id: number }
type Load = { status: 'loading' } | { status: 'error' } | { status: 'ok'; app: Detail }

const BTN =
  'inline-flex h-9 cursor-pointer items-center justify-center gap-2 rounded-(--radius) border border-line-strong bg-transparent px-3.5 text-sm leading-none font-medium text-text no-underline hover:enabled:border-glow disabled:cursor-default disabled:border-line disabled:text-text-faint max-[720px]:h-11 max-[720px]:flex-1'
const INPUT =
  'h-9 w-full rounded-(--radius) border border-line-strong bg-surface-2 px-2.5 text-sm leading-[1.4] text-text focus:outline focus:outline-1 focus:outline-glow'
const AREA = 'min-h-22 w-full resize-y rounded-(--radius) border border-line-strong bg-surface-2 px-2.5 py-2 text-sm leading-[1.4] text-text focus:outline focus:outline-1 focus:outline-glow'
const H2 = 'text-[15px] leading-none font-semibold text-text-dim'
const SVG = { width: 14, height: 14, viewBox: '0 0 24 24', fill: 'none', strokeWidth: 1.5, className: 'flex-none stroke-current', 'aria-hidden': true } as const

// Used to build a create body through toPatch: every blank field is "unchanged", so only filled ones are sent.
const BLANK = {
  id: 0, job_id: null, company: '', title: '', url: null, location: null, status: 'applied', applied_on: '', salary_asked: null,
  salary_currency: null, cover_letter: null, contact_name: null, notes: null, next_step: null, next_step_date: null,
} as unknown as App

const fromApp = (a: App): FormValues => ({
  company: a.company, title: a.title, url: a.url ?? '', location: a.location ?? '', status: a.status, applied_on: a.applied_on,
  salary_asked: a.salary_asked === null ? '' : String(a.salary_asked), salary_currency: a.salary_currency ?? '',
  contact_name: a.contact_name ?? '', next_step: a.next_step ?? '', next_step_date: a.next_step_date ?? '', notes: a.notes ?? '',
  cover_letter: a.cover_letter ?? '',
})
const emptyForm = (): FormValues => ({ ...fromApp(BLANK), applied_on: localDay(new Date()) })

async function serverMessage(res: Response): Promise<string | null> {
  if (res.status !== 422) return null
  const body = (await res.json().catch(() => null)) as { detail?: unknown } | null
  const d = body?.detail
  if (typeof d === 'string') return d
  const first = Array.isArray(d) ? (d[0] as { msg?: unknown } | undefined) : undefined
  return typeof first?.msg === 'string' ? first.msg : 'The server rejected these values.'
}

function Field({ id, label, required, error, children }: { id: string; label: string; required?: boolean; error?: string | null; children: ReactNode }) {
  return (
    <div className="grid gap-1.5">
      <label htmlFor={id} className="text-[13px] leading-normal font-semibold text-text-dim">
        {label}
        {required && <span className="ml-1.5 font-normal text-text-faint">required</span>}
      </label>
      {children}
      {error && (
        <p id={`${id}-err`} className="font-mono text-xs leading-[1.4] text-text">
          {error}
        </p>
      )}
    </div>
  )
}

export default function ApplicationPanel({ open, replace, onDeleted, onClose }: { open: Open; replace: (app: App) => void; onDeleted: (id: number) => void; onClose: () => void }) {
  const add = open.mode === 'add'
  const id = open.mode === 'edit' ? open.id : null
  const dialogRef = useRef<HTMLDialogElement>(null)
  const [load, setLoad] = useState<Load>(add ? { status: 'ok', app: undefined as unknown as Detail } : { status: 'loading' })
  const [tick, setTick] = useState(0)
  const [form, setForm] = useState<FormValues>(emptyForm)
  const [base, setBase] = useState<FormValues>(form)
  const [attempted, setAttempted] = useState(false)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  // Native modal; focus goes back to whatever opened it when the panel unmounts.
  // A deleted card's button is detached by then, so fall back to the page heading.
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null
    const d = dialogRef.current
    if (d && !d.open) d.showModal()
    return () => (opener?.isConnected ? opener : document.querySelector<HTMLElement>('h1'))?.focus()
  }, [])

  useEffect(() => {
    if (id === null) return
    const ctrl = new AbortController()
    fetch(`/api/applications/${id}`, { signal: ctrl.signal })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json() as Promise<Detail>
      })
      .then((app) => {
        setLoad({ status: 'ok', app })
        setForm(fromApp(app))
        setBase(fromApp(app))
      })
      .catch((err: unknown) => {
        if (!(err instanceof DOMException && err.name === 'AbortError')) setLoad({ status: 'error' })
      })
    return () => ctrl.abort()
  }, [id, tick])

  const detail = load.status === 'ok' && !add ? load.app : null
  const linked = detail !== null && detail.job_id !== null
  const dirty = JSON.stringify(form) !== JSON.stringify(base)
  const patch = useMemo(() => (detail ? toPatch(detail, form) : {}), [detail, form])

  const sal = form.salary_asked.trim()
  const errors = {
    company: form.company.trim() === '' && (attempted || !add) ? 'Company is required' : null,
    title: form.title.trim() === '' && (attempted || !add) ? 'Title is required' : null,
    url: form.url.trim() !== '' && !/^https?:\/\//i.test(form.url.trim()) ? 'Start with http:// or https://' : null,
    salary: sal !== '' && !/^\d+$/.test(sal) ? 'Whole number' : null,
  }
  const invalid = Object.values(errors).some(Boolean) || (add && (form.company.trim() === '' || form.title.trim() === ''))

  function requestClose() {
    if (dirty && !confirm('Discard your changes?')) return
    onClose()
  }

  function set(k: keyof FormValues) {
    return (e: { target: { value: string } }) => {
      setForm((f) => ({ ...f, [k]: e.target.value }))
      setSaved(false)
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setAttempted(true)
    if (invalid || saving) return
    setSaving(true)
    setMessage(null)
    try {
      const res = add
        ? await fetch('/api/applications', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(toPatch(BLANK, form) as Create) })
        : await fetch(`/api/applications/${id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(patch) })
      if (!res.ok) {
        setMessage((await serverMessage(res)) ?? 'Could not save. Try again.')
        return
      }
      const app = (await res.json()) as Detail
      replace(app)
      if (add) {
        onClose()
        return
      }
      setLoad({ status: 'ok', app })
      setForm(fromApp(app))
      setBase(fromApp(app))
      setSaved(true)
    } catch {
      setMessage('Could not save. Try again.')
    } finally {
      setSaving(false)
    }
  }

  async function remove() {
    if (!confirm(`Delete this application and its history? This cannot be undone.${linked ? ' The job goes back to seen.' : ''}`)) return
    setDeleting(true)
    setMessage(null)
    try {
      const res = await fetch(`/api/applications/${id}`, { method: 'DELETE' })
      if (!res.ok && res.status !== 404) {
        setMessage('Could not delete. Try again.')
        return
      }
      onDeleted(id as number)
      onClose()
    } catch {
      setMessage('Could not delete. Try again.')
    } finally {
      setDeleting(false)
    }
  }

  const events = detail ? [...detail.events].sort((a, b) => b.occurred_at.localeCompare(a.occurred_at) || b.id - a.id) : []
  const jobFields = !linked && (add || detail !== null)

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="app-h"
      onCancel={(e) => {
        e.preventDefault()
        requestClose()
      }}
      className="m-0 h-full max-h-none w-[480px] max-w-none border-0 border-l border-line bg-surface p-0 text-text inset-y-0 right-0 left-auto open:grid open:grid-rows-[auto_minmax(0,1fr)_auto] backdrop:bg-transparent max-[720px]:w-full max-[720px]:border-l-0"
    >
      <header className="flex items-center justify-between border-b border-line px-6 py-4 max-[720px]:px-4 max-[720px]:py-3">
        <h2 id="app-h" className={H2}>
          {add ? 'Add application' : 'Application'}
        </h2>
        <button type="button" aria-label="Close" onClick={requestClose} className="grid size-8 cursor-pointer place-items-center border-0 bg-transparent text-text-dim hover:text-text">
          <svg {...SVG}>
            <path d="M6 6l12 12M18 6 6 18" />
          </svg>
        </button>
      </header>

      <div className="grid content-start gap-6 overflow-auto p-6 max-[720px]:px-[18px] max-[720px]:py-5">
        {load.status === 'loading' && <p className="text-text-dim">Loading application…</p>}
        {load.status === 'error' && (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-text-dim">Could not load this application.</p>
            <button
              type="button"
              className={`${BTN} max-[720px]:flex-none`}
              onClick={() => {
                setLoad({ status: 'loading' })
                setTick((t) => t + 1)
              }}
            >
              Retry
            </button>
          </div>
        )}
        {add && <p className="max-w-[65ch] text-[15px] leading-[1.5] text-text-dim">For roles found off the radar. To track a radar job, open it and press "I applied".</p>}
        {detail && (
          <div>
            <p className="mb-1.5 font-mono text-[13px] leading-[1.4] text-text-dim">
              {detail.company}
              {detail.location ? ` · ${detail.location}` : ''}
            </p>
            <h3 className="text-[21px] leading-[1.25] font-semibold text-balance min-[521px]:text-2xl">{detail.title}</h3>
            {linked && (
              <p className="mt-2 font-mono text-xs leading-[1.4] text-text-faint">
                From a job on the radar
                {detail.url && (
                  <>
                    {' · '}
                    <a href={detail.url} target="_blank" rel="noopener noreferrer" className="text-text-dim underline">
                      open posting
                    </a>
                  </>
                )}
              </p>
            )}
          </div>
        )}

        {(add || detail) && (
          <form id="app-form" onSubmit={submit} noValidate className="grid gap-4">
            {jobFields && (
              <>
                <Field id="f-company" label="Company" required error={errors.company}>
                  <input id="f-company" className={INPUT} value={form.company} onChange={set('company')} aria-invalid={!!errors.company} aria-describedby={errors.company ? 'f-company-err' : undefined} />
                </Field>
                <Field id="f-title" label="Title" required error={errors.title}>
                  <input id="f-title" className={INPUT} value={form.title} onChange={set('title')} aria-invalid={!!errors.title} aria-describedby={errors.title ? 'f-title-err' : undefined} />
                </Field>
                <Field id="f-url" label="Posting URL" error={errors.url}>
                  <input id="f-url" type="url" inputMode="url" className={INPUT} value={form.url} onChange={set('url')} aria-invalid={!!errors.url} aria-describedby={errors.url ? 'f-url-err' : undefined} />
                </Field>
                <Field id="f-location" label="Location">
                  <input id="f-location" className={INPUT} value={form.location} onChange={set('location')} />
                </Field>
              </>
            )}
            {!add && (
              <Field id="f-status" label="Status">
                <div className="relative">
                  <select id="f-status" value={form.status} onChange={set('status')} className={`${INPUT} cursor-pointer appearance-none pr-8 font-mono text-[13px]`}>
                    {STATUSES.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                  <svg width="10" height="6" viewBox="0 0 10 6" fill="none" aria-hidden="true" className="pointer-events-none absolute top-1/2 right-3 -translate-y-1/2 stroke-text-dim">
                    <path d="m1 1 4 4 4-4" />
                  </svg>
                </div>
              </Field>
            )}
            <Field id="f-applied" label="Applied on">
              <input id="f-applied" type="date" className={INPUT} value={form.applied_on} onChange={set('applied_on')} />
            </Field>
            <div className="grid grid-cols-[1fr_96px] gap-3">
              <Field id="f-salary" label="Salary asked" error={errors.salary}>
                <input id="f-salary" inputMode="numeric" className={INPUT} value={form.salary_asked} onChange={set('salary_asked')} aria-invalid={!!errors.salary} aria-describedby={errors.salary ? 'f-salary-err' : undefined} />
              </Field>
              <Field id="f-currency" label="Currency">
                <input id="f-currency" maxLength={3} className={`${INPUT} uppercase`} value={form.salary_currency} onChange={set('salary_currency')} />
              </Field>
            </div>
            <Field id="f-contact" label="Contact">
              <input id="f-contact" className={INPUT} value={form.contact_name} onChange={set('contact_name')} />
            </Field>
            <div className="grid gap-4 min-[721px]:grid-cols-2 min-[721px]:gap-3">
              <Field id="f-step" label="Next step">
                <input id="f-step" className={INPUT} value={form.next_step} onChange={set('next_step')} />
              </Field>
              <Field id="f-step-date" label="Next step date">
                <input id="f-step-date" type="date" className={INPUT} value={form.next_step_date} onChange={set('next_step_date')} />
              </Field>
            </div>
            <Field id="f-notes" label="Notes">
              <textarea id="f-notes" className={AREA} value={form.notes} onChange={set('notes')} />
            </Field>
            <Field id="f-cover" label="Cover letter">
              <textarea id="f-cover" className={AREA} value={form.cover_letter} onChange={set('cover_letter')} />
            </Field>
            {message && (
              <p role="status" className="rounded-(--radius) border border-line-strong bg-surface-2 px-3 py-2.5 text-sm">
                {message}
              </p>
            )}
          </form>
        )}

        {detail && (
          <section aria-labelledby="hist-h">
            <h3 id="hist-h" className={`${H2} mb-3`}>
              History
            </h3>
            <ol className="m-0 ml-[3px] grid list-none border-l border-line p-0">
              {events.map((ev, i) => (
                <li key={ev.id} className="relative grid gap-0.5 pb-4 pl-5">
                  <span aria-hidden="true" className={`absolute top-1.5 -left-1 size-[7px] rounded-full border ${i === 0 ? 'border-glow bg-glow' : 'border-line-strong bg-bg'}`} />
                  <span className="text-sm leading-[1.4] font-medium">
                    {ev.from_status && <span className="font-normal text-text-dim">{ev.from_status} → </span>}
                    {ev.to_status}
                  </span>
                  <time dateTime={ev.occurred_at} className="font-mono text-xs leading-[1.4] text-text-dim">
                    {dateTime(ev.occurred_at)}
                  </time>
                </li>
              ))}
            </ol>
          </section>
        )}

        {detail && (
          <div className="border-t border-line pt-6">
            <button
              type="button"
              onClick={remove}
              disabled={deleting}
              className="cursor-pointer border-0 bg-transparent p-0 text-sm leading-normal font-medium text-text-dim hover:enabled:text-text hover:enabled:underline disabled:cursor-default"
            >
              {deleting ? 'Deleting…' : 'Delete application'}
            </button>
          </div>
        )}
      </div>

      <footer className="flex items-center justify-end gap-2 border-t border-line px-6 py-3.5 max-[720px]:px-4 max-[720px]:pt-3 max-[720px]:pb-4">
        {saved && !add && <span className="mr-auto font-mono text-xs leading-9 text-text-dim">saved</span>}
        {add ? (
          <>
            <button type="button" className={BTN} onClick={requestClose}>
              Cancel
            </button>
            <button type="submit" form="app-form" className={BTN} disabled={saving}>
              <svg {...SVG}>
                <path d="M12 5v14M5 12h14" />
              </svg>
              Add
            </button>
          </>
        ) : (
          <button type="submit" form="app-form" className={BTN} disabled={saving || Object.keys(patch).length === 0}>
            Save changes
          </button>
        )}
      </footer>
    </dialog>
  )
}
