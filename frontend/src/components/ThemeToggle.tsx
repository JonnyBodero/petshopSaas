import { Moon, Sun } from 'lucide-react'
import { useTheme } from '../hooks/useTheme'

export function ThemeToggle() {
  const { theme, toggleTheme } = useTheme()
  const isDark = theme === 'dark'
  const label = isDark ? 'Ativar tema claro' : 'Ativar tema escuro'

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={label}
      title={label}
      className="group inline-flex size-11 shrink-0 items-center justify-center rounded-full border border-line bg-card/80 text-ink transition-[background-color,border-color,color,transform] duration-[var(--duration-fast)] ease-out hover:bg-pressed active:scale-95 focus-visible:outline-none focus-visible:shadow-[var(--shadow-focus-ring)]"
    >
      {isDark ? (
        <Sun
          aria-hidden="true"
          className="size-5 transition-transform duration-[var(--duration-base)] group-hover:rotate-45"
          strokeWidth={1.75}
        />
      ) : (
        <Moon
          aria-hidden="true"
          className="size-5 transition-transform duration-[var(--duration-base)] group-hover:-rotate-12"
          strokeWidth={1.75}
        />
      )}
    </button>
  )
}
