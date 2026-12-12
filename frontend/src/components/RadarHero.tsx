import { useEffect, useRef, type ReactNode } from 'react'
import type { components } from '../api/schema'
import { blipFor, type FitBand } from '../lib/fit'

type RankedJob = components['schemas']['RankedJob']

const TAU = Math.PI * 2
const TURN = 7000
const TRAIL = 1.3

// Draws the radar into the canvas until the returned cleanup runs.
interface Radar {
  stop: () => void
  redraw: () => void
}
const NOOP: Radar = { stop: () => {}, redraw: () => {} }

function startRadar(
  canvas: HTMLCanvasElement,
  stand: HTMLElement,
  jobsRef: { current: RankedJob[] },
  reduced: boolean,
  matchRef: { current: ReadonlySet<number> | null },
  hiddenRef: { current: ReadonlySet<number> },
): Radar {
  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  const { width: w, height: h } = canvas.getBoundingClientRect()
  const ctx = canvas.getContext('2d')
  if (!ctx || w === 0 || h === 0) return NOOP
  canvas.width = w * dpr
  canvas.height = h * dpr
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

  const css = getComputedStyle(document.documentElement)
  const token = (n: string) => css.getPropertyValue(n).trim()
  const GLOW = token('--color-glow')
  const BG = token('--color-bg')
  const COL: Record<FitBand, string> = {
    strong: token('--color-fit-strong'),
    weak: token('--color-fit-weak'),
    mid: GLOW,
  }

  const R = Math.min(w * 0.46, h * 0.5)
  const X0 = w / 2
  const Y0 = h * 0.4
  const F = R * 2.6
  const TILT = w < 600 ? 0.7 : 0.95

  // three star layers: far/dim/slow, mid, near/bright/fast; par = mouse parallax in px
  const layers = [
    [1400, 0.6, 0.1, 0.18, 0.006, 4],
    [3200, 1.0, 0.2, 0.3, 0.02, 12],
    [11000, 1.7, 0.45, 0.35, 0.05, 28],
  ].map(([per, size, a0, aR, drift, par]) => ({
    size,
    drift,
    par,
    stars: Array.from({ length: Math.round((w * h) / per) }, () => ({
      x: Math.random() * w,
      y: Math.random() * h,
      a: a0 + Math.random() * aR,
    })),
  }))

  const ringDots: { a: number; r: number; al: number }[] = []
  for (let k = 1; k <= 5; k++) {
    const r = (R * k) / 5
    const n = Math.round(r * 0.9)
    for (let j = 0; j < n; j++) ringDots.push({ a: (j / n) * TAU, r, al: 0.62 - k * 0.09 })
  }
  const field = Array.from({ length: Math.round((R * R) / 26) }, () => ({
    a: Math.random() * TAU,
    r: R * Math.sqrt(Math.random()),
  }))
  // Rebuilt at the top of frame when jobsRef.current changes.
  let cachedJobs: RankedJob[] | null = null
  let blips: (ReturnType<typeof blipFor> & {
    fit: RankedJob['fit_score']
    company: RankedJob['company']
    top: boolean
    hit: number
  })[] = []
  let cachedMatch: ReadonlySet<number> | null | undefined // undefined = hits stale
  let cachedHidden: ReadonlySet<number> | undefined
  let hits: boolean[] = []

  // one pre-rendered glow sprite per colour, so flares cost a drawImage, not a gradient per frame
  const sprite = {} as Record<FitBand, HTMLCanvasElement>
  for (const k of ['strong', 'mid', 'weak'] as const) {
    const s = document.createElement('canvas')
    s.width = s.height = 64
    const g = s.getContext('2d')
    if (!g) continue
    const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32)
    gr.addColorStop(0, COL[k])
    gr.addColorStop(1, 'transparent')
    g.fillStyle = gr
    g.fillRect(0, 0, 64, 64)
    sprite[k] = s
  }

  let mx = 0
  let my = 0
  let cx = 0
  let cy = 0
  const onMove = (e: PointerEvent) => {
    mx = (e.clientX / window.innerWidth) * 2 - 1
    my = (e.clientY / window.innerHeight) * 2 - 1
  }
  if (!reduced) window.addEventListener('pointermove', onMove)

  const behind = (beam: number, a: number) => (((beam - a) % TAU) + TAU) % TAU
  let X = 0
  let Y = 0
  let cT = 1
  let sT = 0
  let cY = 1
  let sY = 0
  // disc plane -> screen: tilt back around x, slight yaw from the mouse, perspective divide
  const P = (a: number, r: number): [number, number, number] => {
    const x = Math.cos(a) * r
    const y = Math.sin(a) * r
    const z = -y * sT + x * sY
    const s = F / (F + z)
    return [X + x * cY * s, Y + y * cT * s, s]
  }
  const line = (a1: number, r1: number, a2: number, r2: number) => {
    const [x1, y1] = P(a1, r1)
    const [x2, y2] = P(a2, r2)
    ctx.beginPath()
    ctx.moveTo(x1, y1)
    ctx.lineTo(x2, y2)
    ctx.stroke()
  }

  function frame(now: number, beam: number) {
    if (!ctx) return
    cx += (mx - cx) * 0.05
    cy += (my - cy) * 0.05
    X = X0 + cx * 10
    Y = Y0 + cy * 6
    const tilt = TILT + cy * 0.06
    const yaw = cx * 0.14
    cT = Math.cos(tilt)
    sT = Math.sin(tilt)
    cY = Math.cos(yaw)
    sY = Math.sin(yaw)

    const jobs = jobsRef.current
    if (jobs !== cachedJobs) {
      cachedJobs = jobs
      cachedMatch = undefined
      cachedHidden = undefined
      blips = jobs.map((j, i) => ({
        ...blipFor(j, i, R),
        fit: j.fit_score,
        company: j.company,
        top: i < 3,
        hit: -1e9,
      }))
    }
    const set = matchRef.current
    const hid = hiddenRef.current
    if (set !== cachedMatch || hid !== cachedHidden) {
      cachedMatch = set
      cachedHidden = hid
      hits = jobs.map((j) => (!set || set.has(j.id)) && !hid.has(j.id))
    }

    ctx.clearRect(0, 0, w, h)
    ctx.fillStyle = GLOW
    for (const L of layers) {
      const ox = -cx * L.par
      const oy = -cy * L.par
      for (const s of L.stars) {
        if (!reduced) {
          s.y -= L.drift * 16
          if (s.y < -30) s.y += h + 60
        }
        ctx.globalAlpha = s.a
        ctx.fillRect((((s.x + ox) % w) + w) % w, s.y + oy, L.size, L.size)
      }
    }

    ctx.lineWidth = 1
    ctx.strokeStyle = GLOW
    ctx.globalAlpha = 0.1
    line(0, R * 1.08, Math.PI, R * 1.08)
    line(Math.PI / 2, R * 1.08, -Math.PI / 2, R * 1.08)
    for (let d = 0; d < 360; d += 5) {
      const a = (d / 180) * Math.PI - Math.PI / 2
      const long = d % 30 === 0
      ctx.globalAlpha = long ? 0.4 : 0.18
      line(a, R * 1.02, a, R * (long ? 1.07 : 1.04))
    }
    ctx.font = '10px "JetBrains Mono", monospace'
    ctx.textAlign = 'center'
    ctx.globalAlpha = 0.4
    if (w > 600) {
      for (let d = 0; d < 360; d += 30) {
        const [tx, ty] = P((d / 180) * Math.PI - Math.PI / 2, R * 1.13)
        ctx.fillText(String(d).padStart(3, '0'), tx, ty + 3)
      }
    }

    for (const d of ringDots) {
      const [x, y, s] = P(d.a, d.r)
      ctx.globalAlpha = d.al
      ctx.fillRect(x - 0.6 * s, y - 0.6 * s, 1.2 * s, 1.2 * s)
    }
    for (const d of field) {
      const t = behind(beam, d.a)
      if (t > TRAIL) continue
      const k = 1 - t / TRAIL
      const [x, y, s] = P(d.a, d.r)
      ctx.globalAlpha = k * k * 0.9
      ctx.fillRect(x - 0.75 * s, y - 0.75 * s, 1.5 * s, 1.5 * s)
    }
    for (let r = 4; r < R; r += 3) {
      const [x, y, s] = P(beam, r)
      ctx.globalAlpha = 0.95 - (r / R) * 0.45
      ctx.fillRect(x - 0.8 * s, y - 0.8 * s, 1.6 * s, 1.6 * s)
    }

    const tops: { text: string; bx: number; by: number; alpha: number }[] = []
    blips.forEach((b, bi) => {
      const hit = hits[bi]
      const t = behind(beam, b.angle)
      if (!reduced && t < 0.05 && now - b.hit > 1000) b.hit = now
      const glow = reduced ? Math.max(0, 1 - t / TRAIL) : Math.exp(-(now - b.hit) / 1400)
      const [x, y, s] = P(b.angle, b.distance)
      const size = b.size * s
      if (hit && glow > 0.02) {
        const g = (14 + size * 5) * 2
        ctx.globalAlpha = glow * 0.6
        ctx.drawImage(sprite[b.band], x - g / 2, y - g / 2, g, g)
      }
      ctx.globalAlpha = hit ? Math.min(1, b.baseAlpha + glow * 0.6) : b.baseAlpha * 0.15
      if (b.hollow) {
        ctx.strokeStyle = COL.weak
        ctx.beginPath()
        ctx.arc(x, y, 2.2 * s, 0, TAU)
        ctx.stroke()
      } else {
        ctx.fillStyle = COL[b.band]
        ctx.beginPath()
        ctx.arc(x, y, size, 0, TAU)
        ctx.fill()
      }
      if (b.top && hit) {
        tops.push({ text: `${b.company} ${b.fit}`, bx: x, by: y, alpha: Math.min(1, 0.55 + glow * 0.45) })
      }
      ctx.fillStyle = GLOW
    })

    // fit-scale labels on a backing rect so blips beneath don't collide
    ctx.textAlign = 'left'
    type Box = [number, number, number, number]
    const taken: Box[] = []
    for (let k = 1; k <= 4; k++) {
      const [tx, ty] = P(0, (R * k) / 5)
      const label = String(100 - k * 20)
      const box: Box = [tx + 2, ty - 14, ctx.measureText(label).width + 4, 13]
      taken.push(box)
      ctx.globalAlpha = 1
      ctx.fillStyle = BG
      ctx.fillRect(...box)
      ctx.fillStyle = GLOW
      ctx.globalAlpha = 0.7
      ctx.fillText(label, tx + 4, ty - 4)
    }

    // top-3 labels topmost: right of the blip, else left, else above, avoiding placed labels
    const overlaps = (a: Box, b: Box) => a[0] < b[0] + b[2] && b[0] < a[0] + a[2] && a[1] < b[1] + b[3] && b[1] < a[1] + a[3]
    for (const t of tops) {
      const w = ctx.measureText(t.text).width
      const spots: [number, number][] = [
        [t.bx + 8, t.by - 6],
        [t.bx - 8 - w, t.by - 6],
        [t.bx + 8, t.by - 18],
      ]
      const free = (p: [number, number]): Box => [p[0] - 2, p[1] - 11, w + 4, 13]
      const [lx, ly] = spots.find((p) => taken.every((o) => !overlaps(free(p), o))) ?? spots[0]
      taken.push(free([lx, ly]))
      ctx.globalAlpha = 1
      ctx.fillStyle = BG
      ctx.fillRect(lx - 2, ly - 11, w + 4, 13)
      ctx.fillStyle = GLOW
      ctx.globalAlpha = t.alpha
      ctx.fillText(t.text, lx, ly)
    }
    ctx.globalAlpha = 1
    ctx.beginPath()
    ctx.arc(X, Y, 2, 0, TAU)
    ctx.fill()
  }

  frame(0, -Math.PI / 4)
  stand.style.top = `${P(Math.PI / 2, R * 0.62)[1]}px`
  if (reduced) return { stop: () => {}, redraw: () => frame(0, -Math.PI / 4) }

  let raf = 0
  const t0 = performance.now()
  const loop = (now: number) => {
    frame(now, -Math.PI / 2 + ((now - t0) / TURN) * TAU)
    raf = requestAnimationFrame(loop)
  }
  raf = requestAnimationFrame(loop)
  return {
    stop: () => {
      cancelAnimationFrame(raf)
      window.removeEventListener('pointermove', onMove)
    },
    redraw: () => {},
  }
}

export default function RadarHero({
  jobs,
  status,
  query,
  onQueryChange,
  matchIds,
  hiddenIds,
  nav,
}: {
  jobs: RankedJob[]
  status: 'loading' | 'error' | 'ok'
  query: string
  onQueryChange: (q: string) => void
  matchIds: ReadonlySet<number> | null
  hiddenIds: ReadonlySet<number>
  nav?: ReactNode
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const standRef = useRef<HTMLDivElement>(null)
  const matchRef = useRef(matchIds)
  const hiddenRef = useRef(hiddenIds)
  const radarRef = useRef<Radar>(NOOP)
  const jobsRef = useRef(jobs)

  // Read by the frame loop, so filter changes never rebuild the canvas.
  useEffect(() => {
    matchRef.current = matchIds
    radarRef.current.redraw()
  }, [matchIds])

  useEffect(() => {
    hiddenRef.current = hiddenIds
    radarRef.current.redraw()
  }, [hiddenIds])

  useEffect(() => {
    jobsRef.current = jobs
    radarRef.current.redraw()
  }, [jobs])

  useEffect(() => {
    const canvas = canvasRef.current
    const stand = standRef.current
    if (!canvas || !stand) return
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    radarRef.current = NOOP
    // Fires once on observe, then on every resize: rebuild the scene each time.
    const ro = new ResizeObserver(() => {
      radarRef.current.stop()
      radarRef.current = startRadar(canvas, stand, jobsRef, reduced, matchRef, hiddenRef)
    })
    ro.observe(canvas)
    return () => {
      ro.disconnect()
      radarRef.current.stop()
    }
  }, [])

  return (
    <header className="relative h-[520px] overflow-hidden border-b border-line min-[601px]:h-[min(92vh,900px)] min-[601px]:min-h-[600px]">
      <canvas ref={canvasRef} aria-hidden="true" className="absolute inset-0 h-full w-full" />
      <div className="absolute top-6 left-6">
        <span className="font-dot text-[22px] leading-none font-extrabold tracking-[0.04em] text-text">
          JobRadar
        </span>
      </div>
      {nav && <div className="absolute top-[19px] right-4 left-40 flex justify-end min-[721px]:right-6">{nav}</div>}
      <div
        ref={standRef}
        className="absolute left-1/2 flex w-[calc(100%-32px)] -translate-x-1/2 flex-col items-center gap-3"
      >
        <label className="flex h-[52px] w-[min(100%,520px)] items-center gap-3 rounded-(--radius) border border-line-strong bg-surface-2 px-4 shadow-[0_0_0_1px_var(--color-bg),0_18px_60px_-10px_color-mix(in_srgb,var(--color-glow)_18%,transparent)] focus-within:border-glow">
          <span className="sr-only">Search jobs</span>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" strokeWidth="1.5" className="flex-none stroke-text-dim" aria-hidden="true">
            <circle cx="11" cy="11" r="7" />
            <path d="m20 20-4.2-4.2" />
          </svg>
          <input
            type="search"
            value={query}
            onChange={(e) => onQueryChange(e.target.value)}
            placeholder="Search title, company or stack"
            className="min-w-0 flex-1 border-0 bg-transparent text-text caret-glow outline-0 focus-visible:outline-0! placeholder:text-text-dim [&::-webkit-search-cancel-button]:appearance-none"
          />
          {query && (
            <button
              type="button"
              aria-label="Clear search"
              onClick={() => onQueryChange('')}
              className="group grid size-6 flex-none cursor-pointer place-items-center border-0 bg-transparent p-0"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" strokeWidth="1.5" className="stroke-text-dim group-hover:stroke-text" aria-hidden="true">
                <path d="M6 6l12 12M18 6 6 18" />
              </svg>
            </button>
          )}
        </label>
        <p
          role={status === 'error' ? 'alert' : undefined}
          className="text-center font-mono text-xs leading-[1.4] text-text-dim [text-shadow:0_0_4px_var(--color-bg),0_0_10px_var(--color-bg),0_0_2px_var(--color-bg)]"
        >
          {status === 'loading' && 'Scanning…'}
          {status === 'error' && 'Could not load jobs. Check that the API is running.'}
          {status === 'ok' &&
            (matchIds
              ? `${jobs.filter((j) => matchIds.has(j.id)).length} of ${jobs.length} match`
              : `${jobs.length} jobs on the radar`)}
        </p>
        <p className="text-center font-mono text-xs leading-[1.4] text-text-dim [text-shadow:0_0_4px_var(--color-bg),0_0_10px_var(--color-bg),0_0_2px_var(--color-bg)]">
          Each dot is a job. Closer and brighter means a better fit.
        </p>
        <p className="flex flex-wrap justify-center gap-4 text-center font-mono text-xs leading-[1.4] text-text-dim [text-shadow:0_0_4px_var(--color-bg),0_0_10px_var(--color-bg),0_0_2px_var(--color-bg)]">
          <span className="inline-flex items-center gap-1.5">
            <svg width="10" height="10" aria-hidden="true">
              <circle cx="5" cy="5" r="3.5" className="fill-fit-strong" />
            </svg>
            strong fit, 70+
          </span>
          <span className="inline-flex items-center gap-1.5">
            <svg width="10" height="10" aria-hidden="true">
              <circle cx="5" cy="5" r="3.5" fill="none" strokeWidth="1.2" className="stroke-fit-weak" />
            </svg>
            weak or unscored
          </span>
        </p>
      </div>
    </header>
  )
}
