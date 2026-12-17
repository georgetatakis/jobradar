import type { ReactNode } from 'react'
import { homeHref, onNavClick, usePage, type Page } from '../lib/nav'

const LINKS: { page: Page; label: string; href: () => string }[] = [
  { page: 'home', label: 'Home', href: homeHref },
  { page: 'tracker', label: 'Tracker', href: () => '/tracker' },
  { page: 'pipeline', label: 'Pipeline', href: () => '/pipeline' },
  { page: 'profiles', label: 'Profiles', href: () => '/profiles' },
]

export default function Nav({ health }: { health?: ReactNode }) {
  const current = usePage()
  return (
    <nav aria-label="Main" className="flex flex-wrap items-center justify-end gap-x-1 gap-y-1">
      {health}
      <ul className="m-0 flex list-none gap-1 p-0">
        {LINKS.map((l) => {
          const on = l.page === current
          return (
            <li key={l.page}>
              <a
                href={l.href()}
                onClick={onNavClick}
                aria-current={on ? 'page' : undefined}
                className={`inline-flex h-8 items-center gap-[7px] rounded-(--radius) px-1.5 text-[13px] leading-none font-medium no-underline hover:text-text min-[721px]:px-2.5 min-[721px]:text-sm ${
                  on ? 'text-text underline underline-offset-6 min-[721px]:no-underline' : 'text-text-dim'
                }`}
              >
                <span
                  aria-hidden="true"
                  className={`hidden size-[5px] rounded-full border min-[721px]:block ${on ? 'border-glow bg-glow' : 'border-line-strong'}`}
                />
                {l.label}
              </a>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
