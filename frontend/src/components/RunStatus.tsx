import type { components } from '../api/schema'

type Status = components['schemas']['RunStatus']

export default function RunStatus({ status }: { status: Status }) {
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap font-mono text-[13px] leading-[1.4] text-text ${status === 'failed' ? 'font-bold' : ''}`}>
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" strokeWidth="1.5" className="flex-none stroke-current" aria-hidden="true">
        {status === 'running' ? (
          <>
            <circle cx="12" cy="12" r="9" strokeDasharray="1.5 3" />
            <path d="M12 7v5l3 2" />
          </>
        ) : (
          <circle cx="12" cy="12" r="9" />
        )}
        {status === 'success' && <path d="m8 12.5 2.7 2.7L16 9.8" />}
        {status === 'partial' && <path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor" stroke="none" />}
        {status === 'failed' && <path d="m9 9 6 6M15 9l-6 6" />}
      </svg>
      {status}
    </span>
  )
}
