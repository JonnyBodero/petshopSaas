import { useId } from 'react'
import { Plus } from 'lucide-react'
import { controlClass } from './Form'

export interface QuickOption {
  id: string
  name: string
}

interface QuickSelectProps {
  label: string
  value: string
  onChange: (value: string) => void
  options: QuickOption[]
  placeholder: string
  error?: string
  hint?: string
  required?: boolean
  disabled?: boolean
  quickAddDisabled?: boolean
  onQuickAdd: () => void
  quickAddLabel: string
}

export function QuickSelect({
  label,
  value,
  onChange,
  options,
  placeholder,
  error,
  hint,
  required,
  disabled,
  quickAddDisabled,
  onQuickAdd,
  quickAddLabel,
}: QuickSelectProps) {
  const inputId = useId()
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between gap-3">
        <label htmlFor={inputId} className="block text-caption font-semibold text-ink">
          {label}
          {required ? (
            <span aria-hidden="true" className="ml-0.5 text-danger">
              *
            </span>
          ) : null}
        </label>
        {hint ? <span className="text-micro text-ink-tertiary">{hint}</span> : null}
      </div>
      <div className="flex items-stretch gap-2">
        <select
          id={inputId}
          required={required}
          aria-invalid={error ? 'true' : 'false'}
          aria-describedby={error ? `${inputId}-error` : undefined}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          disabled={disabled}
          className={`${controlClass(Boolean(error))} min-w-0 flex-1 appearance-none`}
        >
          <option value="">{placeholder}</option>
          {options.map((option) => (
            <option key={option.id} value={option.id}>
              {option.name}
            </option>
          ))}
        </select>
        <button
          type="button"
          onClick={onQuickAdd}
          disabled={disabled || quickAddDisabled}
          aria-label={quickAddLabel}
          title={quickAddLabel}
          className="inline-flex size-11 shrink-0 items-center justify-center rounded-[var(--radius-control)] border border-line bg-elevated text-ink transition-[background-color,border-color,color,transform] duration-[var(--duration-fast)] hover:border-accent/50 hover:bg-pressed active:scale-95 focus-visible:outline-none focus-visible:shadow-[var(--shadow-focus-ring)] disabled:cursor-not-allowed disabled:opacity-55"
        >
          <Plus aria-hidden="true" className="size-5" strokeWidth={2} />
        </button>
      </div>
      {error ? (
        <p id={`${inputId}-error`} role="alert" className="mt-1.5 text-micro text-danger">
          {error}
        </p>
      ) : null}
    </div>
  )
}
