import type { components } from '../api/schema'
import { salary, shortDate } from '../lib/format'
import FitRing from './FitRing'

type RankedJob = components['schemas']['RankedJob']
type JobStatus = components['schemas']['JobStatus']

const MARK = 'inline-flex items-center gap-1.5 text-text'

export default function JobCard({
  job,
  index,
  status,
  selected,
  onOpen,
}: {
  job: RankedJob
  index: number
  status: JobStatus
  selected: boolean
  onOpen: () => void
}) {
  const pay = salary(job)
  return (
    <article
      className={`relative grid animate-rise grid-cols-1 gap-y-2 rounded-(--radius) border bg-surface p-[18px] has-[button:focus-visible]:outline has-[button:focus-visible]:outline-glow has-[button:focus-visible]:outline-offset-2 sm:grid-cols-[1fr_auto] sm:gap-x-6 sm:p-6 ${selected ? 'border-glow' : 'border-line hover:border-line-strong'}`}
      style={{ animationDelay: `${index * 110}ms` }}
    >
      <h3 className="text-[17px] leading-[1.3] font-semibold text-balance pr-24 sm:pr-0 sm:text-[19px]">
        <button
          type="button"
          data-job-open={job.id}
          aria-expanded={selected}
          onClick={onOpen}
          className="cursor-pointer border-0 bg-transparent p-0 text-left font-[inherit] text-inherit after:absolute after:inset-0 focus-visible:outline-0!"
        >
          {job.title}
        </button>
      </h3>
      <div className="absolute top-[18px] right-[18px] sm:static sm:col-start-2 sm:row-span-4 sm:row-start-1">
        <FitRing score={job.fit_score} />
      </div>
      <p className="pr-24 text-text-dim sm:pr-0">
        {job.company} · {job.location ?? 'Location not listed'}
      </p>
      <p className="flex flex-wrap items-center gap-x-3.5 gap-y-1.5 font-mono text-[13px] leading-[1.4] text-text-dim">
        <span className="rounded-(--radius) border border-line-strong px-2 py-px text-text lowercase">
          {job.workplace_type}
        </span>
        <span>{pay ?? 'Salary not listed'}</span>
        {job.posted_at && <span>{shortDate(job.posted_at)}</span>}
        {status === 'saved' && (
          <span className={MARK}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" strokeWidth="1.5" className="stroke-current" aria-hidden="true">
              <path d="M6 3h12v18l-6-4-6 4z" />
            </svg>
            saved
          </span>
        )}
        {status === 'applied' && (
          <span className={MARK}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" strokeWidth="1.5" className="stroke-current" aria-hidden="true">
              <path d="M21 3 10 14M21 3l-7 18-4-8-8-4z" />
            </svg>
            applied
          </span>
        )}
        {status === 'hidden' && (
          <span className={MARK}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" strokeWidth="1.5" className="stroke-current" aria-hidden="true">
              <path d="M3 3l18 18M10.6 6.1A9.8 9.8 0 0 1 12 6c5 0 9 6 9 6a17 17 0 0 1-2.6 3.1M6.6 6.6C4.3 8.2 3 12 3 12s4 6 9 6a9 9 0 0 0 4.4-1.1" />
            </svg>
            hidden
          </span>
        )}
      </p>
      <p className="flex flex-wrap gap-x-3 gap-y-1 font-mono text-[13px] leading-[1.4] text-text-dim">
        {(job.tags ?? []).map((t) => (
          <span key={t}>{t}</span>
        ))}
      </p>
    </article>
  )
}
