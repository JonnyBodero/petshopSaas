import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, KeyRound, PawPrint } from 'lucide-react'
import { changePasswordRequest } from '../api/auth'
import { getFieldError, parseApiError } from '../api/errors'
import { ThemeToggle } from '../components/ThemeToggle'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { TextInput } from '../components/ui/Form'
import { useAuth } from '../hooks/useAuth'

export function ChangePassword() {
  const { mustChangePassword, refreshUser, markPasswordChanged, logout } = useAuth()
  const navigate = useNavigate()
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitError(null)
    setSuccessMessage(null)

    const errors: Record<string, string> = {}
    if (!currentPassword) {
      errors.current_password = 'Informe sua senha atual.'
    }
    if (newPassword.length < 8) {
      errors.new_password = 'A nova senha deve ter pelo menos 8 caracteres.'
    } else if (newPassword === currentPassword) {
      errors.new_password = 'A nova senha deve ser diferente da senha atual.'
    }
    if (confirmPassword !== newPassword) {
      errors.confirm_password = 'As senhas não coincidem.'
    }
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) {
      return
    }

    const wasMandatory = mustChangePassword
    setIsSubmitting(true)
    try {
      await changePasswordRequest({
        current_password: currentPassword,
        new_password: newPassword,
      })
      try {
        await refreshUser()
      } catch {
        markPasswordChanged()
      }
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
      if (wasMandatory) {
        navigate('/', { replace: true })
      } else {
        setSuccessMessage('Senha alterada com sucesso.')
      }
    } catch (error: unknown) {
      const parsed = parseApiError(error)
      setFieldErrors({
        current_password: getFieldError(parsed.fields, 'current_password') ?? '',
        new_password: getFieldError(parsed.fields, 'new_password') ?? '',
      })
      if (Object.keys(parsed.fields).length === 0) {
        setSubmitError(parsed.message)
      } else {
        setSubmitError(parsed.message)
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  function handleLogout() {
    logout()
    navigate('/login', { replace: true })
  }

  return (
    <main className="relative flex min-h-dvh w-full items-center justify-center overflow-x-hidden bg-page px-4 py-8 text-ink sm:px-6">
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute -top-40 left-1/2 h-96 w-[min(44rem,120vw)] -translate-x-1/2 rounded-full bg-accent/10 blur-3xl" />
      </div>

      <div className="relative z-10 w-full max-w-md">
        <div className="mb-5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="inline-flex size-10 items-center justify-center rounded-[var(--radius-control)] bg-inverse text-on-inverse">
              <PawPrint aria-hidden="true" className="size-5" strokeWidth={2} />
            </span>
            <span className="text-body-strong font-semibold text-ink">Petshop SaaS</span>
          </div>
          <ThemeToggle />
        </div>

        <form
          onSubmit={handleSubmit}
          noValidate
          className="rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)] sm:p-7"
        >
          <span className="inline-flex size-11 items-center justify-center rounded-[var(--radius-control)] border border-line bg-elevated text-accent">
            <KeyRound aria-hidden="true" className="size-5" strokeWidth={1.85} />
          </span>
          <h1 className="mt-4 font-heading text-[1.75rem] font-semibold leading-tight text-ink">
            {mustChangePassword ? 'Defina uma nova senha' : 'Alterar senha'}
          </h1>
          <p className="mt-1.5 text-caption text-ink-secondary">
            {mustChangePassword
              ? 'Sua senha é temporária. Crie uma nova senha para liberar o acesso ao painel.'
              : 'Informe sua senha atual e escolha uma nova senha com pelo menos 8 caracteres.'}
          </p>

          {mustChangePassword ? (
            <Alert tone="warning" className="mt-4">
              Troca de senha obrigatória antes de acessar as demais funcionalidades.
            </Alert>
          ) : null}

          <div className="mt-5 space-y-4">
            <TextInput
              label="Senha atual"
              type="password"
              autoComplete="current-password"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
              error={fieldErrors.current_password || undefined}
              disabled={isSubmitting}
              required
            />
            <TextInput
              label="Nova senha"
              type="password"
              autoComplete="new-password"
              hint="Mínimo de 8 caracteres"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              error={fieldErrors.new_password || undefined}
              disabled={isSubmitting}
              required
            />
            <TextInput
              label="Confirmar nova senha"
              type="password"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              error={fieldErrors.confirm_password || undefined}
              disabled={isSubmitting}
              required
            />
          </div>

          {submitError ? (
            <Alert tone="error" className="mt-4">
              {submitError}
            </Alert>
          ) : null}
          {successMessage ? (
            <Alert tone="success" className="mt-4">
              {successMessage}
            </Alert>
          ) : null}

          <Button type="submit" disabled={isSubmitting} className="mt-6 w-full">
            {isSubmitting ? 'Salvando...' : 'Salvar nova senha'}
          </Button>

          <div className="mt-4 flex items-center justify-center">
            {mustChangePassword ? (
              <Button variant="ghost" onClick={handleLogout}>
                Sair da conta
              </Button>
            ) : (
              <Link
                to="/"
                className="inline-flex min-h-11 items-center gap-2 rounded-[var(--radius-pill)] px-3 text-caption font-semibold text-link hover:underline"
              >
                <ArrowLeft aria-hidden="true" className="size-4" />
                Voltar ao painel
              </Link>
            )}
          </div>
        </form>
      </div>
    </main>
  )
}
