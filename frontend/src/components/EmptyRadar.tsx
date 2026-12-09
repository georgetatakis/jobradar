const rings: { x: string; y: string }[] = []
for (let i = 1; i <= 5; i++) {
  const r = (56 * i) / 5
  const n = Math.round(r * 0.9)
  for (let j = 0; j < n; j++) {
    const a = (j / n) * Math.PI * 2
    rings.push({ x: (60 + Math.cos(a) * r).toFixed(1), y: (60 + Math.sin(a) * r).toFixed(1) })
  }
}
const sweep = Array.from({ length: 16 }, (_, k) => ({ x: 60 + 3.4 * (k + 1), o: (0.95 - k * 0.04).toFixed(2) }))

export default function EmptyRadar({ onClear }: { onClear: () => void }) {
  return (
    <div className="grid justify-items-center gap-3.5 rounded-(--radius) border border-line px-4 py-16 text-center">
      <svg width="120" height="120" viewBox="0 0 120 120" aria-hidden="true">
        {rings.map((d, i) => (
          <circle key={i} cx={d.x} cy={d.y} r=".8" className="fill-line-strong" />
        ))}
        <g className="origin-[60px_60px] animate-[spin_7s_linear_infinite]" style={{ transformOrigin: '60px 60px' }}>
          {sweep.map((d, k) => (
            <circle key={k} cx={d.x} cy="60" r=".9" className="fill-glow" opacity={d.o} />
          ))}
        </g>
        <circle cx="60" cy="60" r="1.6" className="fill-glow" />
      </svg>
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
