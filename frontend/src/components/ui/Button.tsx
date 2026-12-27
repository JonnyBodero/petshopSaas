import type { ButtonHTMLAttributes } from 'react'

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger'

const BASE =
  'inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-[var(--radius-pill)] px-4 py-2 text-caption font-semibold transition-[opacity,background-color,border-color,color,transform] duration-[var(--duration-fast)] disabled:cursor-not-allowed disabled:opacity-55 active:scale-[0.99] focus-visible:outline-none focus-visible:shadow-[var(--shadow-focus-ring)]'

const VARIANTS: Record<ButtonVariant, string> = {
  primary: 'bg-accent text-on-accent hover:opacity-[0.88]',
  secondary: 'border border-line bg-card text-ink hover:bg-pressed',
  ghost: 'text-ink-secondary hover:bg-pressed hover:text-ink',
  danger: 'border border-danger/30 bg-danger/10 text-danger hover:bg-danger/15',
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
}

export function Button({
  variant = 'primary',
  className = '',
  type = 'button',
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`${BASE} ${VARIANTS[variant]} ${className}`}
      {...props}
    />
  )
}
