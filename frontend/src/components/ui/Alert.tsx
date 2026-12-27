import { CircleCheck, Info, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

type AlertTone = 'error' | 'success' | 'warning' | 'info'

const TONES: Record<AlertTone, string> = {
  error: 'border-danger/30 bg-danger/10 text-danger',
  success: 'border-success/30 bg-success/10 text-success',
  warning: 'border-warning/30 bg-warning/10 text-warning',
  info: 'border-accent/30 bg-accent/10 text-ink',
}

export function Alert({
  tone,
  children,
  className = '',
}: {
  tone: AlertTone
  children: ReactNode
  className?: string
}) {
  const Icon = tone === 'success' ? CircleCheck : tone === 'info' ? Info : TriangleAlert
  return (
    <div
      role={tone === 'error' || tone === 'warning' ? 'alert' : 'status'}
      className={`flex items-start gap-2.5 rounded-[var(--radius-control)] border px-3.5 py-3 text-caption ${TONES[tone]} ${className}`}
    >
      <Icon aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  )
}
