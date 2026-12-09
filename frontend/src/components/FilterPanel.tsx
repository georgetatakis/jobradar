import { useId } from 'react'
import { activeCount, EMPTY_FILTERS, SENIORITIES, STATUSES, WORKPLACES, type Filters } from '../lib/filters'
import FitRing from './FitRing'

function Opt({
  type,
  name,
  value,
  label,
  checked,
  onChange,
}: {
  type: 'checkbox' | 'radio'
  name: string
  value: string
  label: string
  checked: boolean
  onChange: () => void
}) {
  const marker = type === 'radio' ? 'before:rounded-full' : 'before:rounded-(--radius)'
  return (
    <label className="group relative">
      <input type={type} name={name} value={value} checked={checked} onChange={onChange} className="peer absolute inset-0 cursor-pointer opacity-0" />
      <span
        className={`inline-flex h-7.5 items-center gap-[7px] rounded-(--radius) border border-line-strong px-2.5 font-mono text-[13px] leading-none text-text-dim lowercase group-hover:text-text peer-checked:border-glow peer-checked:text-text peer-focus-visible:outline peer-focus-visible:outline-glow peer-focus-visible:outline-offset-2 before:size-[7px] before:border before:border-line-strong before:content-[''] peer-checked:before:border-glow peer-checked:before:bg-glow ${marker}`}
      >
        {label}
      </span>
    </label>
  )
}

const fieldset = 'm-0 grid min-w-0 gap-2.5 border-0 p-0'
const legend = 'mb-2.5 p-0 text-[13px] font-semibold text-text-dim'

export default function FilterPanel({ filters, onChange }: { filters: Filters; onChange: (next: Filters) => void }) {
  const id = useId()
  const set = (patch: Partial<Filters>) => onChange({ ...filters, ...patch, page: 1 })
  const toggle = <T extends string>(list: T[], v: T) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v])

  return (
    <div className="grid gap-7">
      <fieldset className={fieldset}>
        <legend className={legend}>Seniority</legend>
        <div className="flex flex-wrap gap-1.5">
          {SENIORITIES.map((v) => (
            <Opt key={v} type="checkbox" name={`${id}-sen`} value={v} label={v} checked={filters.seniority.includes(v)} onChange={() => set({ seniority: toggle(filters.seniority, v) })} />
          ))}
        </div>
      </fieldset>
      <fieldset className={fieldset}>
        <legend className={legend}>Workplace</legend>
        <div className="flex flex-wrap gap-1.5">
          {WORKPLACES.map((v) => (
            <Opt key={v} type="checkbox" name={`${id}-wp`} value={v} label={v} checked={filters.workplace.includes(v)} onChange={() => set({ workplace: toggle(filters.workplace, v) })} />
          ))}
        </div>
      </fieldset>
      <fieldset className={fieldset}>
        <legend className={legend}>Status</legend>
        <div className="flex flex-wrap gap-1.5">
          <Opt type="radio" name={`${id}-st`} value="any" label="any" checked={filters.status === null} onChange={() => set({ status: null })} />
          {STATUSES.map((v) => (
            <Opt key={v} type="radio" name={`${id}-st`} value={v} label={v} checked={filters.status === v} onChange={() => set({ status: v })} />
          ))}
        </div>
      </fieldset>
      <fieldset className={fieldset}>
        <legend className={legend}>
          <label htmlFor={`${id}-fit`}>Minimum fit</label>
        </legend>
        <div className="flex items-center gap-3">
          <span className="shrink-0">
            <FitRing score={filters.minFit} size={28} compact />
          </span>
          <input
            id={`${id}-fit`}
            type="range"
            min={0}
            max={100}
            step={10}
            value={filters.minFit ?? 0}
            onChange={(e) => set({ minFit: Number(e.target.value) || null })}
            className="h-5 flex-1 bg-transparent accent-glow"
          />
          <output htmlFor={`${id}-fit`} className="min-w-[3ch] font-mono text-[13px] leading-none text-text">
            {filters.minFit ?? 'any'}
          </output>
        </div>
      </fieldset>
      <fieldset className={fieldset}>
        <legend className={legend}>
          <label htmlFor={`${id}-sal`}>Minimum salary</label>
        </legend>
        <div className="flex h-9 items-center gap-2 rounded-(--radius) border border-line-strong bg-surface-2 px-2.5 font-mono text-[13px] leading-none focus-within:border-glow">
          <span className="text-text-dim" aria-hidden="true">
            $
          </span>
          <input
            id={`${id}-sal`}
            inputMode="numeric"
            placeholder="Any"
            value={filters.minSalary === null ? '' : filters.minSalary.toLocaleString('en-US')}
            onChange={(e) => set({ minSalary: Number(e.target.value.replace(/\D/g, '')) || null })}
            className="min-w-0 flex-1 border-0 bg-transparent font-[inherit] text-text caret-glow outline-0 placeholder:text-text-dim"
          />
        </div>
      </fieldset>
      {activeCount(filters) > 0 && (
        <button
          type="button"
          onClick={() => onChange(EMPTY_FILTERS)}
          className="cursor-pointer justify-self-start border-0 bg-transparent p-0 font-mono text-[13px] leading-[1.4] text-text-dim underline underline-offset-3 hover:text-text"
        >
          Clear filters
        </button>
      )}
    </div>
  )
}
