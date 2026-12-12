import { useEffect, useState } from 'react'
import { getRuns, isStale } from '../lib/health'
import { onNavClick } from '../lib/nav'

export default function StaleBadge() {
  const [stale, setStale] = useState(false)
  useEffect(() => {
    const ctrl = new AbortController()
    getRuns(30, ctrl.signal)
      .then((runs) => setStale(isStale(runs, Date.now())))
      .catch(() => {}) // fetch failure or abort: show nothing
    return () => ctrl.abort()
  }, [])
  if (!stale) return null
  return (
    <a
      href="/pipeline"
      onClick={onNavClick}
      className="inline-flex h-8 items-center gap-1.5 rounded-(--radius) border border-line-strong px-2.5 text-[13px] leading-none font-medium text-text no-underline hover:border-glow"
    >
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" strokeWidth="1.5" className="flex-none stroke-text" aria-hidden="true">
        <path d="M12 3 2 20h20z" />
        <path d="M12 10v4M12 17v.5" />
      </svg>
      Worker stale
    </a>
  )
}
