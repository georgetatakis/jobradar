import { fitBand } from '../lib/fit'

const RINGS = 5

const fill = {
  strong: 'fill-fit-strong',
  mid: 'fill-glow',
  weak: 'fill-fit-weak',
}

export default function FitRing({
  score,
  size = 60,
  compact = false,
  stacked = false,
}: {
  score: number | null
  size?: number
  compact?: boolean
  stacked?: boolean
}) {
  const lit = score === null ? 0 : Math.ceil(score / (100 / RINGS))
  const c = size / 2
  const onClass = `${fill[fitBand(score)]} animate-[shimmer_2.4s_ease-in-out_infinite]`
  const dots = []
  for (let i = 1; i <= RINGS; i++) {
    const r = (c - 2) * (i / RINGS)
    const count = Math.round(6 * i + 4)
    const on = i <= lit
    for (let j = 0; j < count; j++) {
      const a = (j / count) * Math.PI * 2 + i * 0.4
      dots.push(
        <circle
          key={`${i}-${j}`}
          cx={(c + Math.cos(a) * r).toFixed(2)}
          cy={(c + Math.sin(a) * r).toFixed(2)}
          r={on ? 1.15 : 0.8}
          className={on ? onClass : 'fill-line-strong'}
          style={on ? { animationDelay: `${((j / count) * 2.4 + i * 0.3).toFixed(2)}s` } : undefined}
        />,
      )
    }
  }
  const label = score === null ? 'Fit score unavailable' : `Fit score ${score} of 100`
  if (compact) {
    return (
      <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size} role="img" aria-label={label}>
        {dots}
      </svg>
    )
  }
  return (
    <div className={stacked ? 'flex flex-col items-center gap-1.5' : 'flex items-center gap-2 sm:flex-col sm:gap-1.5'}>
      <svg
        viewBox={`0 0 ${size} ${size}`}
        width={size}
        height={size}
        className={stacked ? 'size-15' : 'size-11 sm:size-15'}
        role="img"
        aria-label={label}
      >
        {dots}
      </svg>
      <b className="font-dot text-[26px] leading-none font-extrabold text-glow">{score ?? '—'}</b>
    </div>
  )
}
