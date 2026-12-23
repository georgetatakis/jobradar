import { useEffect } from 'react'
import HomePage from './pages/HomePage'
import PipelinePage from './pages/PipelinePage'
import TrackerPage from './pages/TrackerPage'
import ProfilesPage from './pages/ProfilesPage'
import { usePage, type Page } from './lib/nav'

const TITLES: Record<Page, string> = {
  home: 'JobRadar',
  tracker: 'Tracker · JobRadar',
  pipeline: 'Pipeline · JobRadar',
  profiles: 'Search profiles · JobRadar',
}

export default function Root() {
  const page = usePage()
  useEffect(() => {
    document.title = TITLES[page]
  }, [page])
  if (page === 'tracker') return <TrackerPage />
  if (page === 'pipeline') return <PipelinePage />
  if (page === 'profiles') return <ProfilesPage />
  return <HomePage />
}
