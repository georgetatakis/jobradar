import type React from 'react'
import { useSyncExternalStore } from 'react'

export type Page = 'home' | 'tracker' | 'pipeline' | 'profiles'

export const pageFor = (path: string): Page => {
  const p = path.replace(/\/+$/, '')
  return p === '/tracker' ? 'tracker' : p === '/pipeline' ? 'pipeline' : p === '/profiles' ? 'profiles' : 'home'
}

let lastHomeSearch = ''

export const homeHref = () => '/' + lastHomeSearch

export function navigate(href: string) {
  if (pageFor(location.pathname) === 'home') lastHomeSearch = location.search
  if (href !== location.pathname + location.search) history.pushState(null, '', href)
  dispatchEvent(new PopStateEvent('popstate'))
  window.scrollTo(0, 0)
}

const subscribe = (cb: () => void) => {
  window.addEventListener('popstate', cb)
  return () => window.removeEventListener('popstate', cb)
}

export const usePage = (): Page => useSyncExternalStore(subscribe, () => pageFor(location.pathname))

export function onNavClick(e: React.MouseEvent<HTMLAnchorElement>) {
  if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.defaultPrevented) return
  e.preventDefault()
  navigate(e.currentTarget.getAttribute('href') ?? '/')
}
