import type { ReactNode } from 'react'

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: ReactNode
  title: string
  description?: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-[var(--radius-feature)] border border-dashed border-line bg-elevated/60 px-5 py-12 text-center">
      {icon ? (
        <span className="mb-3 inline-flex size-12 items-center justify-center rounded-full bg-pressed text-ink-secondary">
          {icon}
        </span>
      ) : null}
      <p className="text-body-strong font-semibold text-ink">{title}</p>
      {description ? (
        <p className="mt-1.5 max-w-md text-caption text-ink-secondary">{description}</p>
      ) : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  )
}
