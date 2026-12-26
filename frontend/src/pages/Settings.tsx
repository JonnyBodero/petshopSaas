import { useState, type FormEvent } from 'react'
import { Building2, Clock3, Globe2, Save, ShieldCheck } from 'lucide-react'
import { getFieldError, parseApiError } from '../api/errors'
import { getTenant, updateTenant, type Tenant } from '../api/tenant'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { TextInput } from '../components/ui/Form'
import { LoadingState } from '../components/ui/LoadingState'
import { PageHeader } from '../components/ui/PageHeader'
import { useAsyncData } from '../hooks/useAsyncData'
import { useAuth } from '../hooks/useAuth'

const COMMON_TIMEZONES = [
  'America/Sao_Paulo',
  'America/Manaus',
  'America/Belem',
  'America/Fortaleza',
  'America/Recife',
  'America/Maceio',
  'America/Bahia',
  'America/Cuiaba',
  'America/Campo_Grande',
  'America/Porto_Velho',
  'America/Boa_Vista',
  'America/Rio_Branco',
  'America/Noronha',
  'America/New_York',
  'Europe/Lisbon',
  'UTC',
]

function TenantForm({ tenant, onSaved }: { tenant: Tenant; onSaved: (tenant: Tenant) => void }) {
  const [name, setName] = useState(tenant.name)
  const [timezone, setTimezone] = useState(tenant.timezone)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const isDirty = name.trim() !== tenant.name || timezone.trim() !== tenant.timezone

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    setSuccessMessage(null)

    const errors: Record<string, string> = {}
    if (!name.trim()) errors.name = 'Informe o nome do petshop.'
    if (!timezone.trim()) errors.timezone = 'Informe o fuso horário (ex.: America/Sao_Paulo).'
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return

    setIsSubmitting(true)
    try {
      const updated = await updateTenant({
        name: name.trim(),
        timezone: timezone.trim(),
      })
      setName(updated.name)
      setTimezone(updated.timezone)
      setSuccessMessage('Configurações salvas com sucesso.')
      onSaved(updated)
    } catch (error: unknown) {
      const parsed = parseApiError(error)
      setFieldErrors(parsed.fields)
      setFormError(parsed.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  function handleReset() {
    setName(tenant.name)
    setTimezone(tenant.timezone)
    setFieldErrors({})
    setFormError(null)
    setSuccessMessage(null)
  }

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      className="rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)] sm:p-6"
    >
      <div className="flex items-start gap-3">
        <span className="inline-flex size-11 shrink-0 items-center justify-center rounded-[var(--radius-control)] bg-accent/12 text-accent">
          <Building2 aria-hidden="true" className="size-5" strokeWidth={1.85} />
        </span>
        <div className="min-w-0">
          <h2 className="font-heading text-[1.375rem] font-semibold text-ink">
            Dados do petshop
          </h2>
          <p className="mt-0.5 text-caption text-ink-secondary">
            O nome identifica o estabelecimento no painel. O fuso horário define como datas e
            horários dos atendimentos são interpretados.
          </p>
        </div>
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <TextInput
          label="Nome do petshop"
          value={name}
          onChange={(event) => {
            setName(event.target.value)
            setSuccessMessage(null)
          }}
          error={fieldErrors.name || undefined}
          placeholder="Ex.: Petshop Amigo Fiel"
          maxLength={150}
          required
          disabled={isSubmitting}
        />
        <TextInput
          label="Fuso horário (IANA)"
          value={timezone}
          onChange={(event) => {
            setTimezone(event.target.value)
            setSuccessMessage(null)
          }}
          error={getFieldError(fieldErrors, 'timezone') || undefined}
          hint="Ex.: America/Sao_Paulo"
          placeholder="America/Sao_Paulo"
          list="tenant-timezone-options"
          maxLength={64}
          required
          disabled={isSubmitting}
        />
        <datalist id="tenant-timezone-options">
          {COMMON_TIMEZONES.map((zone) => (
            <option key={zone} value={zone} />
          ))}
        </datalist>
      </div>

      <div className="mt-4 flex items-start gap-2.5 rounded-[var(--radius-control)] bg-elevated px-3.5 py-3 text-micro text-ink-secondary">
        <Globe2 aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-accent" />
        <p>
          Use um identificador de fuso da base IANA. Alterações de fuso não recalculam
          agendamentos já registrados, apenas novas interpretações de data e hora.
        </p>
      </div>

      {formError ? (
        <Alert tone="error" className="mt-4">
          {formError}
        </Alert>
      ) : null}
      {successMessage ? (
        <Alert tone="success" className="mt-4">
          {successMessage}
        </Alert>
      ) : null}

      <div className="mt-5 flex flex-wrap justify-end gap-2">
        <Button
          variant="secondary"
          onClick={handleReset}
          disabled={isSubmitting || (!isDirty && !successMessage && !formError)}
        >
          Descartar alterações
        </Button>
        <Button type="submit" disabled={isSubmitting || !isDirty}>
          <Save aria-hidden="true" className="size-4" />
          {isSubmitting ? 'Salvando...' : 'Salvar configurações'}
        </Button>
      </div>
    </form>
  )
}

export function Settings() {
  const { user } = useAuth()
  const tenantState = useAsyncData(() => getTenant(), 'tenant-settings')

  return (
    <div>
      <PageHeader
        title="Configurações"
        description="Ajuste as informações do tenant do petshop. Apenas administradores podem alterar essas configurações."
      />

      {tenantState.error ? (
        <Alert tone="error" className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{tenantState.error}</span>
            <Button variant="secondary" onClick={tenantState.reload}>
              Tentar novamente
            </Button>
          </div>
        </Alert>
      ) : null}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <div>
          {tenantState.isLoading && !tenantState.data ? (
            <LoadingState label="Carregando configurações..." />
          ) : tenantState.data ? (
            <TenantForm
              key={tenantState.data.id}
              tenant={tenantState.data}
              onSaved={(updated) => tenantState.setData(updated)}
            />
          ) : null}
        </div>

        <aside className="space-y-6">
          <section className="rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)]">
            <div className="flex items-center gap-2.5">
              <Clock3 aria-hidden="true" className="size-5 text-accent" />
              <h2 className="font-heading text-[1.25rem] font-semibold text-ink">
                Identificação do tenant
              </h2>
            </div>
            <dl className="mt-4 space-y-3 text-caption">
              <div>
                <dt className="text-micro font-semibold uppercase tracking-[0.4px] text-ink-tertiary">
                  ID do tenant
                </dt>
                <dd className="mt-1 break-all rounded-[var(--radius-control)] bg-elevated px-3 py-2 font-code text-micro text-ink-secondary">
                  {tenantState.data?.id ?? '—'}
                </dd>
              </div>
              <div>
                <dt className="text-micro font-semibold uppercase tracking-[0.4px] text-ink-tertiary">
                  Administrador conectado
                </dt>
                <dd className="mt-1 text-ink">
                  {user?.name} · {user?.email}
                </dd>
              </div>
            </dl>
          </section>

          <section className="rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)]">
            <div className="flex items-center gap-2.5">
              <ShieldCheck aria-hidden="true" className="size-5 text-accent" />
              <h2 className="font-heading text-[1.25rem] font-semibold text-ink">
                Isolamento por tenant
              </h2>
            </div>
            <p className="mt-2 text-caption text-ink-secondary">
              O tenant é derivado exclusivamente do seu token de acesso no servidor. Nenhum
              identificador de tenant é enviado pelo navegador nas requisições de domínio.
            </p>
          </section>
        </aside>
      </div>
    </div>
  )
}
