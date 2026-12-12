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

// still: sweep stopped and dimmed. The global reduced-motion rule stops the spin otherwise.
export default function DotRadar({ still = false, className = '' }: { still?: boolean; className?: string }) {
  return (
    <svg width="120" height="120" viewBox="0 0 120 120" aria-hidden="true" className={className}>
      {rings.map((d, i) => (
        <circle key={i} cx={d.x} cy={d.y} r=".8" className="fill-line-strong" />
      ))}
      <g
        className={still ? 'opacity-35' : 'animate-[spin_7s_linear_infinite]'}
        style={{ transformOrigin: '60px 60px' }}
      >
        {sweep.map((d, k) => (
          <circle key={k} cx={d.x} cy="60" r=".9" className="fill-glow" opacity={d.o} />
        ))}
      </g>
      <circle cx="60" cy="60" r="1.6" className="fill-glow" />
    </svg>
  )
}
