import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'

export function controlClass(hasError = false): string {
  return [
    'min-h-11 w-full rounded-[var(--radius-control)] border bg-input px-3.5 py-2.5 text-caption text-ink transition-[border-color,box-shadow,background-color] duration-[var(--duration-fast)] placeholder:text-ink-tertiary focus:outline-none focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-60',
    hasError
      ? 'border-danger shadow-[var(--shadow-error)]'
      : 'border-line focus:border-accent focus:shadow-[var(--shadow-focus)]',
  ].join(' ')
}

interface FieldProps {
  label: string
  htmlFor: string
  error?: string
  hint?: string
  required?: boolean
  children: ReactNode
  className?: string
}

export function Field({ label, htmlFor, error, hint, required, children, className = '' }: FieldProps) {
  return (
    <div className={className}>
      <div className="mb-1.5 flex items-baseline justify-between gap-3">
        <label htmlFor={htmlFor} className="block text-caption font-semibold text-ink">
          {label}
          {required ? (
            <span aria-hidden="true" className="ml-0.5 text-danger">
              *
            </span>
          ) : null}
        </label>
        {hint ? <span className="text-micro text-ink-tertiary">{hint}</span> : null}
      </div>
      {children}
      {error ? (
        <p id={`${htmlFor}-error`} role="alert" className="mt-1.5 text-micro text-danger">
          {error}
        </p>
      ) : null}
    </div>
  )
}

interface TextInputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  error?: string
  hint?: string
  containerClassName?: string
}

export function TextInput({
  label,
  error,
  hint,
  id,
  required,
  containerClassName,
  className = '',
  ...props
}: TextInputProps) {
  const autoId = useId()
  const inputId = id ?? autoId
  return (
    <Field
      label={label}
      htmlFor={inputId}
      error={error}
      hint={hint}
      required={required}
      className={containerClassName}
    >
      <input
        id={inputId}
        required={required}
        aria-invalid={error ? 'true' : 'false'}
        aria-describedby={error ? `${inputId}-error` : undefined}
        className={`${controlClass(Boolean(error))} ${className}`}
        {...props}
      />
    </Field>
  )
}

interface SelectInputProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string
  error?: string
  hint?: string
  containerClassName?: string
  children: ReactNode
}

export function SelectInput({
  label,
  error,
  hint,
  id,
  required,
  containerClassName,
  className = '',
  children,
  ...props
}: SelectInputProps) {
  const autoId = useId()
  const inputId = id ?? autoId
  return (
    <Field
      label={label}
      htmlFor={inputId}
      error={error}
      hint={hint}
      required={required}
      className={containerClassName}
    >
      <select
        id={inputId}
        required={required}
        aria-invalid={error ? 'true' : 'false'}
        aria-describedby={error ? `${inputId}-error` : undefined}
        className={`${controlClass(Boolean(error))} appearance-none ${className}`}
        {...props}
      >
        {children}
      </select>
    </Field>
  )
}

interface TextAreaInputProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label: string
  error?: string
  hint?: string
  containerClassName?: string
}

export function TextAreaInput({
  label,
  error,
  hint,
  id,
  required,
  containerClassName,
  className = '',
  ...props
}: TextAreaInputProps) {
  const autoId = useId()
  const inputId = id ?? autoId
  return (
    <Field
      label={label}
      htmlFor={inputId}
      error={error}
      hint={hint}
      required={required}
      className={containerClassName}
    >
      <textarea
        id={inputId}
        required={required}
        aria-invalid={error ? 'true' : 'false'}
        aria-describedby={error ? `${inputId}-error` : undefined}
        className={`${controlClass(Boolean(error))} min-h-24 resize-y ${className}`}
        {...props}
      />
    </Field>
  )
}
