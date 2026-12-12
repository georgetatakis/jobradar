import { homeHref, onNavClick } from '../lib/nav'
import Nav from './Nav'

export default function TopBar() {
  return (
    <header className="flex h-16 items-center justify-between gap-4 border-b border-line px-4 min-[721px]:px-6">
      <a
        href={homeHref()}
        onClick={onNavClick}
        className="font-dot text-[19px] leading-none font-extrabold tracking-[0.04em] text-text no-underline min-[721px]:text-[22px]"
      >
        JobRadar
      </a>
      <Nav />
    </header>
  )
}
