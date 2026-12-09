// Mock-up helpers shared by the three directions. Real data from GET /jobs?limit=3 on 2026-12-08.
const JOBS = [
  { id: 161, company: 'Ramp', title: 'Research Engineer, Benchmarks & Evaluation', location: 'New York, NY (HQ)', workplace_type: 'hybrid', fit_score: 80, salary_min: null, salary_max: null, salary_currency: null, tags: ['python', 'sql'], posted_at: '2026-11-03T00:39:43Z' },
  { id: 184, company: 'Supabase', title: 'FinOps Data Engineer', location: 'Remote, Global', workplace_type: 'remote', fit_score: 80, salary_min: null, salary_max: null, salary_currency: null, tags: ['aws', 'gcp', 'dbt', 'python', 'bigquery', 'terraform', 'lambda', 'sql', 'bash'], posted_at: '2026-10-14T16:54:28Z' },
  { id: 162, company: 'Ramp', title: 'Research Engineer, Agentic Systems', location: 'Remote (US)', workplace_type: 'remote', fit_score: 80, salary_min: null, salary_max: null, salary_currency: null, tags: ['python'], posted_at: '2026-11-18T21:30:13Z' },
]

const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches

function setupCanvas(canvas) {
  const dpr = Math.min(devicePixelRatio || 1, 2)
  const { width, height } = canvas.getBoundingClientRect()
  canvas.width = width * dpr
  canvas.height = height * dpr
  const ctx = canvas.getContext('2d')
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  return { ctx, w: width, h: height }
}

// Run a per-frame step forever, or a fixed number of steps once when motion is reduced.
function animate(step, warmup = 160) {
  if (REDUCED) { for (let i = 0; i < warmup; i++) step(); return }
  for (let i = 0; i < warmup; i++) step()
  const loop = () => { step(); requestAnimationFrame(loop) }
  requestAnimationFrame(loop)
}

// Black-hole vortex: streaks spiral into a hole, a stream of particles rises from the floor into it.
function vortex(canvas, { cx = 0.5, cy = 0.38, hole = 0.11, floor = true } = {}) {
  const { ctx, w, h } = setupCanvas(canvas)
  const X = w * cx, Y = h * cy, R = Math.min(w, h * 1.4) * hole, MAX = Math.hypot(w, h) * 0.75
  const n = Math.round(Math.min(5200, (w * h) / 170))
  const disk = Array.from({ length: n }, () => spawnDisk(true))
  const stream = Array.from({ length: Math.round(n / 5) }, () => spawnStream(true))
  const stars = Array.from({ length: Math.round(n / 3) }, () => ({ x: Math.random() * w, y: Math.random() * h, a: Math.random() * 0.5, s: Math.random() < 0.08 ? 1.4 : 0.7 }))

  function spawnDisk(anywhere) {
    const r = anywhere ? R + Math.pow(Math.random(), 2.4) * MAX : R + MAX * (0.25 + Math.random() * 0.75)
    return { a: Math.random() * Math.PI * 2, r, px: null, py: null }
  }
  function spawnStream(anywhere) {
    return { t: anywhere ? Math.random() : 0, off: (Math.random() - 0.5) * (Math.random() < 0.6 ? 0.5 : 1.6), sp: 0.002 + Math.random() * 0.004 }
  }

  return animate(() => {
    ctx.fillStyle = 'rgba(0,0,0,0.22)'
    ctx.fillRect(0, 0, w, h)
    for (const s of stars) { ctx.fillStyle = `rgba(255,255,255,${s.a})`; ctx.fillRect(s.x, s.y, s.s, s.s) }
    ctx.lineCap = 'round'
    for (const p of disk) {
      const x = X + Math.cos(p.a) * p.r, y = Y + Math.sin(p.a) * p.r * 0.86
      if (p.px !== null) {
        const near = Math.max(0, 1 - (p.r - R) / (MAX * 0.55))
        ctx.strokeStyle = `rgba(255,255,255,${0.1 + Math.pow(near, 1.6) * 0.9})`
        ctx.lineWidth = 0.5 + near * 1.3
        ctx.beginPath(); ctx.moveTo(p.px, p.py); ctx.lineTo(x, y); ctx.stroke()
      }
      p.px = x; p.py = y
      p.a += 1.6 / Math.pow(p.r, 0.95)
      p.r -= 0.12 + 14 / p.r
      if (p.r < R) Object.assign(p, spawnDisk(false))
    }
    if (floor) {
      // the lit path from the viewer's ground up into the rim
      for (const s of stream) {
        const t = s.t, k = 1 - t
        const x = X + s.off * w * 0.5 * k * k
        const y = h - (h - (Y + R)) * t
        const sz = 0.7 + k * 1.8
        ctx.fillStyle = `rgba(255,255,255,${0.25 + t * 0.7})`
        ctx.fillRect(x, y, sz, sz)
        s.t += s.sp * (1 + t * 2)
        if (s.t >= 1) Object.assign(s, spawnStream(false))
      }
    }
    ctx.globalCompositeOperation = 'lighter'
    const g = ctx.createRadialGradient(X, Y + R * 0.4, R * 0.9, X, Y + R * 0.4, R * 3.2)
    g.addColorStop(0, 'rgba(255,255,255,0.06)'); g.addColorStop(1, 'rgba(255,255,255,0)')
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
    ctx.globalCompositeOperation = 'source-over'
    ctx.fillStyle = '#000'
    ctx.beginPath(); ctx.ellipse(X, Y, R, R * 0.92, 0, 0, Math.PI * 2); ctx.fill()
  })
}

// Starfield grain with a slow drift; meant to sit behind empty space only.
function starfield(canvas, density = 1) {
  const { ctx, w, h } = setupCanvas(canvas)
  const stars = Array.from({ length: Math.round((w * h) / 900 * density) }, () => ({ x: Math.random() * w, y: Math.random() * h, a: 0.05 + Math.random() * 0.4, s: Math.random() < 0.04 ? 1.5 : 0.8, v: 0.02 + Math.random() * 0.06 }))
  animate(() => {
    ctx.clearRect(0, 0, w, h)
    for (const s of stars) {
      ctx.fillStyle = `rgba(255,255,255,${s.a})`
      ctx.fillRect(s.x, s.y, s.s, s.s)
      s.y -= s.v; if (s.y < 0) s.y = h
    }
  }, 1)
}

// Halftone terrain: a dot grid whose dot size follows rolling hills, like the particle-figure ref.
function halftone(canvas, { gap = 7, phase = 0 } = {}) {
  const { ctx, w, h } = setupCanvas(canvas)
  let t = phase
  animate(() => {
    ctx.clearRect(0, 0, w, h)
    ctx.fillStyle = '#fff'
    for (let y = 0; y < h; y += gap) for (let x = 0; x < w; x += gap) {
      const ridge = h * (0.55 + 0.12 * Math.sin(x / w * 5 + t) + 0.07 * Math.sin(x / w * 13 - t * 1.7))
      const d = (y - ridge) / h
      if (d < -0.02) continue
      const lit = Math.max(0, 1 - Math.abs(d - 0.04) * 6) * (0.6 + 0.4 * Math.sin(x * 0.05 + y * 0.03))
      const r = lit * gap * 0.38
      if (r < 0.25) continue
      ctx.globalAlpha = 0.25 + lit * 0.75
      ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill()
    }
    ctx.globalAlpha = 1
    t += 0.0025
  }, 1)
}

// Concentric dotted rings; one lit ring per 20 points, the rest stay at line grey.
function radarRing(score, size = 64, { rings = 5 } = {}) {
  const lit = score == null ? 0 : Math.ceil(score / (100 / rings))
  const c = size / 2
  let dots = ''
  for (let i = 1; i <= rings; i++) {
    const r = (c - 2) * (i / rings)
    const count = Math.round(6 * i + 4)
    const on = i <= lit
    for (let j = 0; j < count; j++) {
      const a = (j / count) * Math.PI * 2 + i * 0.4
      dots += `<circle cx="${(c + Math.cos(a) * r).toFixed(2)}" cy="${(c + Math.sin(a) * r).toFixed(2)}" r="${on ? 1.15 : 0.8}" class="${on ? 'dot-on' : 'dot-off'}" style="--d:${((j / count) * 2.4 + i * 0.3).toFixed(2)}s"/>`
    }
  }
  const label = score == null ? 'Fit score unavailable' : `Fit score ${score} of 100`
  const band = score == null || score < 40 ? 'weak' : score >= 70 ? 'strong' : ''
  return `<svg class="ring ${band}" viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" role="img" aria-label="${label}">${dots}</svg>`
}

const fmtDate = (s) => new Date(s).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
const fmtSalary = (j) => {
  if (j.salary_min == null) return '<span class="dim">Salary not listed</span>'
  const f = new Intl.NumberFormat('en-US', { style: 'currency', currency: j.salary_currency || 'USD', maximumFractionDigits: 0 })
  return f.format(j.salary_min) + (j.salary_max != null ? '–' + f.format(j.salary_max) : '')
}

function cardHTML(j, i, ringSize = 60) {
  return `<article class="card" style="--i:${i}">
    <h3>${j.title}</h3>
    <div class="score">${radarRing(j.fit_score, ringSize)}<b>${j.fit_score ?? '—'}</b></div>
    <p class="who">${j.company} · ${j.location}</p>
    <p class="meta"><span class="chip">${j.workplace_type}</span><span>${fmtSalary(j)}</span><span>${fmtDate(j.posted_at)}</span></p>
    <p class="tags">${j.tags.map((t) => `<span>${t}</span>`).join('')}</p>
  </article>`
}
