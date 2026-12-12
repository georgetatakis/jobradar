import DotRadar from './DotRadar'

export default function EmptyRadar({ onClear }: { onClear: () => void }) {
  return (
    <div className="grid justify-items-center gap-3.5 rounded-(--radius) border border-line px-4 py-16 text-center">
      <DotRadar />
      <b className="text-[17px] leading-[1.3] font-semibold text-text">No jobs match</b>
      <p className="text-text-dim">Nothing on the radar fits these filters. Try a lower minimum fit or fewer options.</p>
      <button
        type="button"
        onClick={onClear}
        className="inline-flex h-9 cursor-pointer items-center justify-center gap-2 rounded-(--radius) border border-line-strong bg-transparent px-3.5 text-sm leading-none font-medium text-text hover:border-glow"
      >
        Clear filters
      </button>
    </div>
  )
}
