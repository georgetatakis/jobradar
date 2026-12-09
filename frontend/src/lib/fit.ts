export type FitBand = 'strong' | 'mid' | 'weak'

export function fitBand(score: number | null): FitBand {
  if (score === null || score < 40) return 'weak'
  return score >= 70 ? 'strong' : 'mid'
}

const TAU = Math.PI * 2

// Polar position and look of one radar blip. size and baseAlpha are before perspective scaling.
export function blipFor(job: { id: number; fit_score: number | null }, index: number, radius: number) {
  const band = fitBand(job.fit_score)
  const fit = job.fit_score ?? 0
  return {
    band,
    angle: (index * 2.39996 + (job.id % 7) * 0.05) % TAU,
    distance: radius * Math.max(0.08, 1 - fit / 100) * (0.94 + ((job.id * 37) % 13) / 100),
    size: 1 + (fit / 100) * 1.8,
    baseAlpha: 0.2 + (fit / 100) * 0.6,
    hollow: band === 'weak',
  }
}

// Case-insensitive, trimmed; an empty query matches everything.
export function matchesQuery(job: { title: string; company: string; tags: string[] | null }, q: string) {
  const n = q.trim().toLowerCase()
  return !n || [job.title, job.company, ...(job.tags ?? [])].some((f) => f.toLowerCase().includes(n))
}
