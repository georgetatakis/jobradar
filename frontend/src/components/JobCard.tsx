import type { components } from '../api/schema'
import FitRing from './FitRing'

type RankedJob = components['schemas']['RankedJob']

const shortDate = (s: string) =>
  new Date(s).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })

function salary(j: RankedJob): string | null {
  if (j.salary_min === null) return null
  const f = new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: j.salary_currency || 'USD',
    maximumFractionDigits: 0,
  })
  return f.format(j.salary_min) + (j.salary_max !== null ? '–' + f.format(j.salary_max) : '')
}

export default function JobCard({ job, index }: { job: RankedJob; index: number }) {
  const pay = salary(job)
  return (
    <article
      className="relative grid animate-rise grid-cols-1 gap-y-2 sm:static sm:grid-cols-[1fr_auto] sm:gap-x-6 rounded-(--radius) border border-line bg-surface p-[18px] hover:border-line-strong sm:p-6"
      style={{ animationDelay: `${index * 110}ms` }}
    >
      <h3 className="text-[17px] leading-[1.3] font-semibold text-balance pr-24 sm:pr-0 sm:text-[19px]">{job.title}</h3>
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
      </p>
      <p className="flex flex-wrap gap-x-3 gap-y-1 font-mono text-[13px] leading-[1.4] text-text-dim">
        {(job.tags ?? []).map((t) => (
          <span key={t}>{t}</span>
        ))}
      </p>
    </article>
  )
}
