import { useState, type ChangeEvent, type FormEvent } from 'react'
import { isAxiosError } from 'axios'
import {
  ArrowRight,
  CalendarDays,
  ChartColumn,
  CircleCheck,
  Eye,
  EyeOff,
  LoaderCircle,
  Lock,
  Mail,
  PawPrint,
  ShieldCheck,
  TriangleAlert,
} from 'lucide-react'
import {
  loginRequest,
  saveSession,
  type ApiErrorEnvelope,
  type LoginPayload,
} from '../api/auth'
import { ThemeToggle } from '../components/ThemeToggle'

interface FormErrors {
  email?: string
  password?: string
}

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const featureHighlights = [
  {
    icon: CalendarDays,
    title: 'Agenda organizada',
    description: 'Banhos, tosas e atendimentos sem conflitos de horário.',
  },
  {
    icon: PawPrint,
    title: 'Tutores e pets',
    description: 'Histórico completo de cada cliente em um só lugar.',
  },
  {
    icon: ChartColumn,
    title: 'Estoque e financeiro',
    description: 'Vendas, produtos e resultados com clareza.',
  },
]

function validateForm(email: string, password: string): FormErrors {
  const errors: FormErrors = {}
  const normalizedEmail = email.trim()

  if (!normalizedEmail) {
    errors.email = 'Informe seu e-mail.'
  } else if (!EMAIL_PATTERN.test(normalizedEmail)) {
    errors.email = 'Informe um e-mail válido.'
  }

  if (!password) {
    errors.password = 'Informe sua senha.'
  } else if (password.length < 8) {
    errors.password = 'A senha deve ter pelo menos 8 caracteres.'
  }

  return errors
}

function getFieldErrors(error: unknown): FormErrors {
  if (!isAxiosError<ApiErrorEnvelope>(error)) {
    return {}
  }

  const details = error.response?.data?.errors
  if (!Array.isArray(details)) {
    return {}
  }

  const fieldErrors: FormErrors = {}
  for (const detail of details) {
    if (!detail || typeof detail !== 'object' || typeof detail.message !== 'string') {
      continue
    }
    if (detail.field === 'email') {
      fieldErrors.email = detail.message
    }
    if (detail.field === 'password') {
      fieldErrors.password = detail.message
    }
  }

  return fieldErrors
}

function getErrorMessage(error: unknown): string {
  if (isAxiosError<ApiErrorEnvelope>(error)) {
    const apiMessage = error.response?.data?.message
    if (typeof apiMessage === 'string' && apiMessage.trim().length > 0) {
      return apiMessage
    }
    if (error.code === 'ECONNABORTED') {
      return 'O servidor demorou para responder. Tente novamente.'
    }
    if (!error.response) {
      return 'Não foi possível conectar à API. Verifique sua conexão e tente novamente.'
    }
  }
  return 'Não foi possível entrar. Tente novamente em instantes.'
}

export function Login() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [errors, setErrors] = useState<FormErrors>({})
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const inputClassName = (hasError: boolean) =>
    [
      'min-h-11 w-full rounded-[var(--radius-control)] border bg-input py-2.5 pl-11 text-body text-ink transition-[border-color,box-shadow,background-color] duration-[var(--duration-fast)] focus:outline-none focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-60',
      hasError
        ? 'border-danger shadow-[var(--shadow-error)]'
        : 'border-line focus:border-accent focus:shadow-[var(--shadow-focus)]',
    ].join(' ')

  function handleEmailChange(event: ChangeEvent<HTMLInputElement>) {
    setEmail(event.target.value)
    if (errors.email) {
      setErrors((current) => ({ ...current, email: undefined }))
    }
    if (submitError) {
      setSubmitError(null)
    }
    if (successMessage) {
      setSuccessMessage(null)
    }
  }

  function handlePasswordChange(event: ChangeEvent<HTMLInputElement>) {
    setPassword(event.target.value)
    if (errors.password) {
      setErrors((current) => ({ ...current, password: undefined }))
    }
    if (submitError) {
      setSubmitError(null)
    }
    if (successMessage) {
      setSuccessMessage(null)
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitError(null)
    setSuccessMessage(null)

    const validationErrors = validateForm(email, password)
    setErrors(validationErrors)
    if (validationErrors.email || validationErrors.password) {
      return
    }

    setIsSubmitting(true)
    try {
      const payload: LoginPayload = { email: email.trim(), password }
      const response = await loginRequest(payload)
      saveSession(response)
      setPassword('')
      setSuccessMessage(
        response.must_change_password
          ? `Login realizado. ${response.user.name}, altere sua senha temporária antes de continuar.`
          : `Login realizado com sucesso. Bem-vindo(a), ${response.user.name}.`,
      )
    } catch (error) {
      const fieldErrors = getFieldErrors(error)
      if (Object.keys(fieldErrors).length > 0) {
        setErrors(fieldErrors)
      }
      setSubmitError(getErrorMessage(error))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="relative flex min-h-dvh w-full items-center justify-center overflow-x-hidden bg-page px-4 py-8 text-ink sm:px-6 sm:py-10 lg:px-8 lg:py-12">
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute -top-40 left-1/2 h-96 w-[min(44rem,120vw)] -translate-x-1/2 rounded-full bg-accent/10 blur-3xl" />
        <div className="absolute -bottom-48 -right-24 size-96 rounded-full bg-link/10 blur-3xl" />
      </div>

      <div className="relative z-10 grid w-full max-w-5xl items-center gap-10 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)] lg:gap-14 xl:gap-20">
        <section aria-labelledby="brand-heading" className="hidden lg:flex lg:flex-col">
          <div className="flex items-center gap-3">
            <span className="inline-flex size-11 items-center justify-center rounded-[var(--radius-control)] bg-inverse text-on-inverse shadow-[var(--shadow-card)]">
              <PawPrint aria-hidden="true" className="size-5" strokeWidth={2} />
            </span>
            <span className="text-body-strong font-semibold">Petshop SaaS</span>
          </div>

          <p className="mt-10 text-micro font-semibold uppercase tracking-[0.5px] text-ink-tertiary">
            Gestão para petshops
          </p>
          <h1
            id="brand-heading"
            className="mt-3 max-w-[12ch] font-heading text-heading font-semibold text-ink xl:text-display"
          >
            Cuidado e gestão para o seu petshop.
          </h1>
          <p className="mt-5 max-w-[34rem] text-subtitle text-ink-secondary">
            Agenda, tutores, pets, estoque e financeiro em uma experiência simples, rápida e
            feita para o seu dia a dia.
          </p>

          <ul className="mt-10 space-y-4">
            {featureHighlights.map((feature) => {
              const Icon = feature.icon
              return (
                <li key={feature.title} className="flex items-start gap-3.5">
                  <span className="mt-0.5 inline-flex size-10 shrink-0 items-center justify-center rounded-[var(--radius-control)] border border-line bg-card text-accent shadow-[var(--shadow-card)]">
                    <Icon aria-hidden="true" className="size-[18px]" strokeWidth={1.75} />
                  </span>
                  <div>
                    <p className="text-body-strong font-semibold text-ink">{feature.title}</p>
                    <p className="mt-0.5 text-caption text-ink-secondary">
                      {feature.description}
                    </p>
                  </div>
                </li>
              )
            })}
          </ul>
        </section>

        <section
          aria-labelledby="login-heading"
          className="mx-auto w-full max-w-md lg:mx-0 lg:max-w-none"
        >
          <form
            onSubmit={handleSubmit}
            noValidate
            className="rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)] transition-colors duration-[var(--duration-base)] sm:p-8"
          >
            <div className="mb-7 flex items-start justify-between gap-4">
              <div className="min-w-0">
                <div className="mb-5 flex items-center gap-2.5 lg:hidden">
                  <span className="inline-flex size-9 items-center justify-center rounded-[var(--radius-control)] bg-inverse text-on-inverse">
                    <PawPrint aria-hidden="true" className="size-[18px]" />
                  </span>
                  <span className="text-caption font-semibold text-ink">Petshop SaaS</span>
                </div>
                <p className="text-micro font-semibold uppercase tracking-[0.5px] text-ink-tertiary">
                  Acesso restrito
                </p>
                <h2
                  id="login-heading"
                  className="mt-2 font-heading text-[length:2rem] font-semibold leading-[1.1] tracking-[-0.28px] text-ink sm:text-heading"
                >
                  Bem-vindo de volta.
                </h2>
                <p className="mt-2 text-caption text-ink-secondary">
                  Entre com suas credenciais para acessar o painel do seu petshop.
                </p>
              </div>
              <ThemeToggle />
            </div>

            <div className="space-y-5">
              <div>
                <label
                  htmlFor="email"
                  className="mb-1.5 block text-caption font-semibold text-ink"
                >
                  E-mail
                </label>
                <div className="relative">
                  <Mail
                    aria-hidden="true"
                    className="pointer-events-none absolute left-3.5 top-1/2 size-[18px] -translate-y-1/2 text-ink-tertiary"
                    strokeWidth={1.75}
                  />
                  <input
                    id="email"
                    name="email"
                    type="email"
                    inputMode="email"
                    autoComplete="email"
                    autoCapitalize="none"
                    spellCheck={false}
                    placeholder="voce@example.com"
                    value={email}
                    onChange={handleEmailChange}
                    disabled={isSubmitting}
                    aria-invalid={errors.email ? 'true' : 'false'}
                    aria-describedby={errors.email ? 'email-error' : undefined}
                    className={`${inputClassName(Boolean(errors.email))} pr-3.5`}
                  />
                </div>
                {errors.email ? (
                  <p id="email-error" className="mt-1.5 text-micro text-danger">
                    {errors.email}
                  </p>
                ) : null}
              </div>

              <div>
                <div className="mb-1.5 flex items-baseline justify-between gap-3">
                  <label
                    htmlFor="password"
                    className="block text-caption font-semibold text-ink"
                  >
                    Senha
                  </label>
                  <span className="text-micro text-ink-tertiary">Mínimo de 8 caracteres</span>
                </div>
                <div className="relative">
                  <Lock
                    aria-hidden="true"
                    className="pointer-events-none absolute left-3.5 top-1/2 size-[18px] -translate-y-1/2 text-ink-tertiary"
                    strokeWidth={1.75}
                  />
                  <input
                    id="password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    placeholder="Digite sua senha"
                    value={password}
                    onChange={handlePasswordChange}
                    disabled={isSubmitting}
                    aria-invalid={errors.password ? 'true' : 'false'}
                    aria-describedby={errors.password ? 'password-error' : undefined}
                    className={`${inputClassName(Boolean(errors.password))} pr-14`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((current) => !current)}
                    aria-label={showPassword ? 'Ocultar senha' : 'Mostrar senha'}
                    aria-pressed={showPassword}
                    className="absolute right-1 top-1/2 inline-flex size-11 -translate-y-1/2 items-center justify-center rounded-[var(--radius-control)] text-ink-secondary transition-colors duration-[var(--duration-fast)] hover:text-ink focus-visible:outline-none focus-visible:shadow-[var(--shadow-focus-ring)]"
                  >
                    {showPassword ? (
                      <EyeOff aria-hidden="true" className="size-[18px]" strokeWidth={1.75} />
                    ) : (
                      <Eye aria-hidden="true" className="size-[18px]" strokeWidth={1.75} />
                    )}
                  </button>
                </div>
                {errors.password ? (
                  <p id="password-error" className="mt-1.5 text-micro text-danger">
                    {errors.password}
                  </p>
                ) : null}
              </div>
            </div>

            {submitError ? (
              <div
                role="alert"
                className="mt-5 flex items-start gap-2.5 rounded-[var(--radius-control)] border border-danger/30 bg-danger/10 px-3.5 py-3 text-caption text-danger"
              >
                <TriangleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
                <span>{submitError}</span>
              </div>
            ) : null}

            {successMessage ? (
              <div
                role="status"
                className="mt-5 flex items-start gap-2.5 rounded-[var(--radius-control)] border border-accent/30 bg-accent/10 px-3.5 py-3 text-caption text-ink"
              >
                <CircleCheck
                  aria-hidden="true"
                  className="mt-0.5 size-4 shrink-0 text-accent"
                />
                <span>{successMessage}</span>
              </div>
            ) : null}

            <button
              type="submit"
              disabled={isSubmitting}
              className="mt-6 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-[var(--radius-pill)] bg-accent px-5 py-2.5 text-body-strong font-semibold text-on-accent transition-[opacity,transform] duration-[var(--duration-fast)] hover:opacity-[0.88] active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline-none focus-visible:shadow-[var(--shadow-focus-ring)]"
            >
              {isSubmitting ? (
                <>
                  <LoaderCircle
                    aria-hidden="true"
                    className="size-[18px] animate-spin"
                    strokeWidth={2}
                  />
                  Entrando...
                </>
              ) : (
                <>
                  Entrar
                  <ArrowRight aria-hidden="true" className="size-[18px]" strokeWidth={2} />
                </>
              )}
            </button>

            <p className="mt-4 text-center text-micro text-ink-tertiary">
              Esqueceu a senha? Solicite a redefinição ao administrador do seu petshop.
            </p>
          </form>

          <div className="mt-5 flex items-center justify-between gap-4 px-1 text-micro text-ink-tertiary">
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck aria-hidden="true" className="size-3.5" />
              Conexão protegida
            </span>
            <span>Petshop SaaS © 2026</span>
          </div>
        </section>
      </div>
    </main>
  )
}
