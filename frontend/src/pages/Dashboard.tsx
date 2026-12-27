import type { ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  CalendarDays,
  ChartColumn,
  ClipboardList,
  PawPrint,
  Plus,
  ShoppingCart,
  Sparkles,
  Users,
} from 'lucide-react'
import {
  APPOINTMENT_STATUS_LABELS,
  listAppointments,
  type Appointment,
} from '../api/appointments'
import type { FinancialSummary } from '../api/financial'
import { getFinancialSummary } from '../api/financial'
import { listProducts } from '../api/products'
import { listServices } from '../api/services'
import { listTutors } from '../api/tutors'
import { listUsers } from '../api/users'
import { NAV_ITEMS } from '../components/layout/AppLayout'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { LoadingState } from '../components/ui/LoadingState'
import { useAsyncData } from '../hooks/useAsyncData'
import { useAuth } from '../hooks/useAuth'
import {
  APPOINTMENT_STATUS_TONES,
  formatCurrency,
  formatDateOnlyLong,
  formatTime,
  monthRange,
  ROLE_LABELS,
  toLocalDateString,
} from '../lib/format'

interface DashboardData {
  appointments: Appointment[]
  summary: FinancialSummary | null
  tutorsTotal: number | null
  servicesTotal: number | null
  productsTotal: number | null
  usersTotal: number | null
}

function StatCard({
  label,
  value,
  hint,
  icon,
}: {
  label: string
  value: string
  hint?: string
  icon?: ReactNode
}) {
  return (
    <div className="rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <p className="text-micro font-semibold uppercase tracking-[0.4px] text-ink-tertiary">
          {label}
        </p>
        {icon ? <span className="text-accent">{icon}</span> : null}
      </div>
      <p className="mt-2 font-heading text-[1.75rem] font-semibold leading-none text-ink">
        {value}
      </p>
      {hint ? <p className="mt-2 text-micro text-ink-tertiary">{hint}</p> : null}
    </div>
  )
}

export function Dashboard() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const today = toLocalDateString()
  const range = monthRange()

  const { data, error, isLoading, reload } = useAsyncData<DashboardData>(async () => {
    if (!user) {
      throw new Error('Sessão indisponível.')
    }

    if (user.role === 'admin') {
      const [appointments, summary, tutors, services, products, users] = await Promise.all([
        listAppointments({ data_inicial: today, limit: 100 }),
        getFinancialSummary(range.start, range.end),
        listTutors({ limit: 1 }),
        listServices({ limit: 1 }),
        listProducts({ limit: 1 }),
        listUsers({ limit: 1 }),
      ])
      return {
        appointments: appointments.items,
        summary,
        tutorsTotal: tutors.total,
        servicesTotal: services.total,
        productsTotal: products.total,
        usersTotal: users.total,
      }
    }

    if (user.role === 'attendant') {
      const [appointments, tutors, services, products] = await Promise.all([
        listAppointments({ data_inicial: today, limit: 100 }),
        listTutors({ limit: 1 }),
        listServices({ limit: 1 }),
        listProducts({ limit: 1 }),
      ])
      return {
        appointments: appointments.items,
        summary: null,
        tutorsTotal: tutors.total,
        servicesTotal: services.total,
        productsTotal: products.total,
        usersTotal: null,
      }
    }

    const appointments = await listAppointments({ limit: 100 })
    return {
      appointments: appointments.items,
      summary: null,
      tutorsTotal: null,
      servicesTotal: null,
      productsTotal: null,
      usersTotal: null,
    }
  }, `${user?.id ?? 'anon'}-${today}-${range.start}`)

  if (!user) {
    return null
  }

  const firstName = (user.name.trim().split(/\s+/)[0] || user.name).replace(/\.+$/, '')
  const quickLinks = NAV_ITEMS.filter(
    (item) => item.to !== '/' && item.roles.includes(user.role),
  ).map((item) => ({
    ...item,
    children: item.children?.filter((child) => child.roles.includes(user.role)),
  }))
  const appointments = data?.appointments ?? []
  const statusCounts = appointments.reduce<Record<string, number>>((acc, item) => {
    acc[item.status] = (acc[item.status] ?? 0) + 1
    return acc
  }, {})

  return (
    <div className="space-y-6">
      <section className="relative overflow-hidden rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)] sm:p-7">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-16 -top-24 size-72 rounded-full bg-accent/10 blur-3xl"
        />
        <div className="relative z-10 flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <p className="text-micro font-semibold uppercase tracking-[0.5px] text-ink-tertiary">
              {formatDateOnlyLong()}
            </p>
            <h1 className="mt-2 font-heading text-[2rem] font-semibold leading-tight tracking-[-0.28px] text-ink sm:text-[2.5rem]">
              Olá, {firstName}.
            </h1>
            <p className="mt-2 text-caption text-ink-secondary sm:text-body">
              {user.role === 'admin'
                ? 'Acompanhe o dia do petshop, a agenda e os resultados financeiros em um só lugar.'
                : user.role === 'attendant'
                  ? 'Veja os atendimentos de hoje e agilize o cadastro de tutores, pets, serviços e vendas.'
                  : 'Confira seus atendimentos de hoje e atualize o status de cada serviço.'}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {user.role === 'admin' || user.role === 'attendant' ? (
              <>
                <Button onClick={() => navigate('/pdv')}>
                  <ShoppingCart aria-hidden="true" className="size-4" />
                  Abrir PDV
                </Button>
                <Button variant="secondary" onClick={() => navigate('/agenda')}>
                  <CalendarDays aria-hidden="true" className="size-4" />
                  Ver agenda
                </Button>
              </>
            ) : (
              <Button onClick={() => navigate('/agenda')}>
                <ClipboardList aria-hidden="true" className="size-4" />
                Meus atendimentos de hoje
              </Button>
            )}
          </div>
        </div>
      </section>

      {error ? (
        <Alert tone="error">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{error}</span>
            <Button variant="secondary" onClick={reload}>
              Tentar novamente
            </Button>
          </div>
        </Alert>
      ) : null}

      {isLoading && !data ? (
        <LoadingState label="Carregando visão geral..." />
      ) : data ? (
        <>
          {user.role === 'admin' && data.summary ? (
            <section aria-label="Resumo financeiro do mês" className="grid gap-4 sm:grid-cols-3">
              <StatCard
                label="Receita líquida do mês"
                value={formatCurrency(data.summary.total_revenue)}
                hint="Vendas menos estornos"
                icon={<ChartColumn aria-hidden="true" className="size-4" />}
              />
              <StatCard
                label="Despesas do mês"
                value={formatCurrency(data.summary.total_expense)}
                hint="Despesas lançadas no período"
                icon={<ClipboardList aria-hidden="true" className="size-4" />}
              />
              <StatCard
                label="Saldo do mês"
                value={formatCurrency(data.summary.balance)}
                hint="Receita líquida menos despesas"
                icon={<Sparkles aria-hidden="true" className="size-4" />}
              />
            </section>
          ) : null}

          <section
            aria-label={user.role === 'professional' ? 'Resumo dos atendimentos de hoje' : 'Indicadores'}
            className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
          >
            {user.role === 'professional' ? (
              <>
                <StatCard
                  label="Atendimentos hoje"
                  value={String(appointments.length)}
                  icon={<CalendarDays aria-hidden="true" className="size-4" />}
                />
                <StatCard label="Agendados" value={String(statusCounts.agendado ?? 0)} />
                <StatCard label="Em atendimento" value={String(statusCounts.em_atendimento ?? 0)} />
                <StatCard label="Concluídos" value={String(statusCounts.concluido ?? 0)} />
              </>
            ) : (
              <>
                <StatCard
                  label="Agendamentos hoje"
                  value={String(appointments.length)}
                  icon={<CalendarDays aria-hidden="true" className="size-4" />}
                />
                <StatCard
                  label="Tutores ativos"
                  value={String(data.tutorsTotal ?? 0)}
                  icon={<PawPrint aria-hidden="true" className="size-4" />}
                />
                <StatCard
                  label="Serviços ativos"
                  value={String(data.servicesTotal ?? 0)}
                  icon={<Sparkles aria-hidden="true" className="size-4" />}
                />
                {user.role === 'admin' ? (
                  <StatCard
                    label="Usuários ativos"
                    value={String(data.usersTotal ?? 0)}
                    icon={<Users aria-hidden="true" className="size-4" />}
                  />
                ) : (
                  <StatCard
                    label="Produtos ativos"
                    value={String(data.productsTotal ?? 0)}
                    icon={<ShoppingCart aria-hidden="true" className="size-4" />}
                  />
                )}
              </>
            )}
          </section>

          <div className="grid gap-6 xl:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
            <section className="rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)] sm:p-6">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="font-heading text-[1.375rem] font-semibold text-ink">
                    {user.role === 'professional' ? 'Meus atendimentos de hoje' : 'Agenda de hoje'}
                  </h2>
                  <p className="mt-0.5 text-micro text-ink-tertiary">
                    {appointments.length === 1
                      ? '1 atendimento programado'
                      : `${appointments.length} atendimentos programados`}
                  </p>
                </div>
                <Link
                  to="/agenda"
                  className="inline-flex min-h-11 items-center gap-1.5 rounded-[var(--radius-pill)] px-3 text-caption font-semibold text-link hover:underline"
                >
                  Ver agenda
                  <ArrowRight aria-hidden="true" className="size-4" />
                </Link>
              </div>

              {appointments.length === 0 ? (
                <EmptyState
                  icon={<CalendarDays aria-hidden="true" className="size-5" />}
                  title="Nenhum atendimento para hoje"
                  description={
                    user.role === 'professional'
                      ? 'Quando houver atendimentos atribuídos a você, eles aparecerão aqui.'
                      : 'Os agendamentos do dia aparecerão aqui conforme forem criados.'
                  }
                  action={
                    user.role === 'professional' ? undefined : (
                      <Button onClick={() => navigate('/agenda')}>
                        <Plus aria-hidden="true" className="size-4" />
                        Abrir agenda
                      </Button>
                    )
                  }
                />
              ) : (
                <ul className="divide-y divide-line">
                  {appointments.slice(0, 6).map((appointment) => (
                    <li key={appointment.id} className="flex flex-wrap items-center gap-3 py-3 first:pt-0 last:pb-0">
                      <span className="inline-flex min-w-[4.25rem] flex-col rounded-[var(--radius-control)] bg-elevated px-2.5 py-2 text-center">
                        <span className="text-caption font-semibold text-ink">
                          {formatTime(appointment.start_at)}
                        </span>
                        <span className="text-nano text-ink-tertiary">
                          {appointment.duration_minutes} min
                        </span>
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-caption font-semibold text-ink">
                          {appointment.pet.name} · {appointment.service.name}
                        </p>
                        <p className="truncate text-micro text-ink-tertiary">
                          Tutor(a): {appointment.tutor.name}
                        </p>
                      </div>
                      <Badge tone={APPOINTMENT_STATUS_TONES[appointment.status]}>
                        {APPOINTMENT_STATUS_LABELS[appointment.status]}
                      </Badge>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)] sm:p-6">
              <h2 className="font-heading text-[1.375rem] font-semibold text-ink">
                Acessos rápidos
              </h2>
              <p className="mt-0.5 text-micro text-ink-tertiary">
                Atalhos disponíveis para o perfil {ROLE_LABELS[user.role]}.
              </p>
              <div className="mt-4 grid gap-2.5 sm:grid-cols-2 xl:grid-cols-1">
                {quickLinks.map((item) => {
                  const Icon = item.icon
                  const children = item.children ?? []
                  return (
                    <div
                      key={item.to}
                      className={
                        children.length > 0
                          ? 'rounded-[var(--radius-control)] border border-line bg-elevated p-2 sm:col-span-2 xl:col-span-1'
                          : ''
                      }
                    >
                      <Link
                        to={item.to}
                        className="group flex min-h-11 items-center gap-3 rounded-[var(--radius-control)] border border-line bg-elevated px-3.5 py-2.5 text-caption font-semibold text-ink transition-colors duration-[var(--duration-fast)] hover:border-accent/40 hover:bg-pressed"
                      >
                        <span className="inline-flex size-9 shrink-0 items-center justify-center rounded-[var(--radius-control)] bg-card text-accent shadow-[var(--shadow-card)]">
                          <Icon aria-hidden="true" className="size-[18px]" strokeWidth={1.85} />
                        </span>
                        <span className="min-w-0 flex-1 truncate">{item.label}</span>
                        <ArrowRight
                          aria-hidden="true"
                          className="size-4 shrink-0 text-ink-tertiary transition-transform duration-[var(--duration-fast)] group-hover:translate-x-0.5 group-hover:text-accent"
                        />
                      </Link>
                      {children.length > 0 ? (
                        <div className="mt-1.5 grid gap-1 pl-2">
                          {children.map((child) => (
                            <Link
                              key={child.to}
                              to={child.to}
                              className="group flex min-h-11 items-center gap-2 rounded-[var(--radius-control)] px-3 py-2 text-micro font-semibold text-ink-secondary transition-colors duration-[var(--duration-fast)] hover:bg-pressed hover:text-ink"
                            >
                              <span className="min-w-0 flex-1 truncate">{child.label}</span>
                              <ArrowRight
                                aria-hidden="true"
                                className="size-3.5 shrink-0 text-ink-tertiary group-hover:text-accent"
                              />
                            </Link>
                          ))}
                        </div>
                      ) : null}
                    </div>
                  )
                })}
              </div>
            </section>
          </div>
        </>
      ) : null}
    </div>
  )
}
