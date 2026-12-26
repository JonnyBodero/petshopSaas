import { LoaderCircle } from 'lucide-react'

export function LoadingState({ label = 'Carregando...' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2.5 rounded-[var(--radius-feature)] border border-line bg-card px-5 py-12 text-caption text-ink-secondary">
      <LoaderCircle aria-hidden="true" className="size-5 animate-spin text-accent" />
      <span>{label}</span>
    </div>
  )
}
