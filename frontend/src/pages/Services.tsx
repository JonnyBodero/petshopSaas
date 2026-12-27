import { useState, type FormEvent } from 'react'
import { Clock, LoaderCircle, Plus, Scissors } from 'lucide-react'
import { getFieldError, parseApiError } from '../api/errors'
import {
  createService,
  deactivateService,
  listServices,
  reactivateService,
  updateService,
  type Service,
  type ServicePayload,
} from '../api/services'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { TextInput } from '../components/ui/Form'
import { LoadingState } from '../components/ui/LoadingState'
import { Modal } from '../components/ui/Modal'
import { PageHeader } from '../components/ui/PageHeader'
import { Pagination } from '../components/ui/Pagination'
import { useAsyncData } from '../hooks/useAsyncData'
import { useAuth } from '../hooks/useAuth'
import { formatCurrency, formatDecimalInput, normalizeMoneyInput } from '../lib/format'

const PAGE_SIZE = 20

function ServiceFormModal({
  service,
  onClose,
  onSaved,
}: {
  service: Service | null
  onClose: () => void
  onSaved: () => void
}) {
  const [name, setName] = useState(service?.name ?? '')
  const [duration, setDuration] = useState(
    service ? String(service.estimated_duration_minutes) : '60',
  )
  const [priceSmall, setPriceSmall] = useState(formatDecimalInput(service?.price_small))
  const [priceMedium, setPriceMedium] = useState(formatDecimalInput(service?.price_medium))
  const [priceLarge, setPriceLarge] = useState(formatDecimalInput(service?.price_large))
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const errors: Record<string, string> = {}
    if (!name.trim()) errors.name = 'Informe o nome do serviço.'
    const durationNumber = Number(duration)
    if (!Number.isInteger(durationNumber) || durationNumber <= 0) {
      errors.estimated_duration_minutes = 'Informe uma duração inteira maior que zero.'
    }
    const small = normalizeMoneyInput(priceSmall)
    const medium = normalizeMoneyInput(priceMedium)
    const large = normalizeMoneyInput(priceLarge)
    if (!small) errors.price_small = 'Informe um preço válido (ex.: 45,00).'
    if (!medium) errors.price_medium = 'Informe um preço válido (ex.: 60,00).'
    if (!large) errors.price_large = 'Informe um preço válido (ex.: 80,00).'
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0 || !small || !medium || !large) return

    const payload: ServicePayload = {
      name: name.trim(),
      estimated_duration_minutes: durationNumber,
      price_small: small,
      price_medium: medium,
      price_large: large,
    }
    setIsSubmitting(true)
    try {
      if (service) {
        await updateService(service.id, payload)
      } else {
        await createService(payload)
      }
      onSaved()
      onClose()
    } catch (error: unknown) {
      const parsed = parseApiError(error)
      setFieldErrors(parsed.fields)
      setFormError(parsed.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={service ? 'Editar serviço' : 'Novo serviço'}
      description="Defina a duração estimada e os preços por porte do pet."
      size="lg"
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextInput
            label="Nome"
            value={name}
            onChange={(event) => setName(event.target.value)}
            error={fieldErrors.name || undefined}
            placeholder="Ex.: Banho e tosa"
            required
            disabled={isSubmitting}
            containerClassName="sm:col-span-2"
          />
          <TextInput
            label="Duração estimada (min)"
            type="number"
            min={1}
            step={1}
            value={duration}
            onChange={(event) => setDuration(event.target.value)}
            error={fieldErrors.estimated_duration_minutes || undefined}
            required
            disabled={isSubmitting}
          />
          <div className="hidden sm:block" />
          <TextInput
            label="Preço pequeno (R$)"
            inputMode="decimal"
            value={priceSmall}
            onChange={(event) => setPriceSmall(event.target.value)}
            error={getFieldError(fieldErrors, 'price_small') || undefined}
            placeholder="45,00"
            required
            disabled={isSubmitting}
          />
          <TextInput
            label="Preço médio (R$)"
            inputMode="decimal"
            value={priceMedium}
            onChange={(event) => setPriceMedium(event.target.value)}
            error={fieldErrors.price_medium || undefined}
            placeholder="60,00"
            required
            disabled={isSubmitting}
          />
          <TextInput
            label="Preço grande (R$)"
            inputMode="decimal"
            value={priceLarge}
            onChange={(event) => setPriceLarge(event.target.value)}
            error={fieldErrors.price_large || undefined}
            placeholder="80,00"
            required
            disabled={isSubmitting}
            containerClassName="sm:col-span-2"
          />
        </div>
        {formError ? <Alert tone="error">{formError}</Alert> : null}
        <div className="flex flex-wrap justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose} disabled={isSubmitting}>
            Cancelar
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Salvando...' : service ? 'Salvar alterações' : 'Cadastrar serviço'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export function Services() {
  const { user } = useAuth()
  const canManage = user?.role === 'admin'
  const [includeInactive, setIncludeInactive] = useState(false)
  const [page, setPage] = useState(1)
  const [formModal, setFormModal] = useState<{ service: Service | null } | null>(null)
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; message: string } | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)

  const servicesState = useAsyncData(
    () =>
      listServices({
        include_inactive: canManage && includeInactive,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      }),
    `${canManage ? includeInactive : false}-${page}`,
  )

  async function toggleService(service: Service) {
    if (!canManage) return
    setBusyId(service.id)
    setFeedback(null)
    try {
      if (service.is_active) {
        await deactivateService(service.id)
        setFeedback({ tone: 'success', message: `${service.name} foi desativado.` })
      } else {
        await reactivateService(service.id)
        setFeedback({ tone: 'success', message: `${service.name} foi reativado.` })
      }
      servicesState.reload()
    } catch (error: unknown) {
      setFeedback({ tone: 'error', message: parseApiError(error).message })
    } finally {
      setBusyId(null)
    }
  }

  const services = servicesState.data?.items ?? []

  return (
    <div>
      <PageHeader
        title="Serviços"
        description={
          canManage
            ? 'Gerencie o catálogo de banhos, tosas e demais serviços, com preços por porte e duração.'
            : 'Consulte o catálogo de serviços ativos usado na agenda e no PDV.'
        }
        actions={
          canManage ? (
            <Button onClick={() => setFormModal({ service: null })}>
              <Plus aria-hidden="true" className="size-4" />
              Novo serviço
            </Button>
          ) : undefined
        }
      />

      {feedback ? (
        <Alert tone={feedback.tone} className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{feedback.message}</span>
            <Button variant="ghost" onClick={() => setFeedback(null)} className="min-h-11 px-3 text-micro">
              Fechar
            </Button>
          </div>
        </Alert>
      ) : null}

      {canManage ? (
        <div className="mb-4">
          <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-[var(--radius-control)] border border-line bg-card px-3 text-caption text-ink-secondary">
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(event) => {
                setIncludeInactive(event.target.checked)
                setPage(1)
              }}
              className="size-5 accent-[var(--accent)]"
            />
            Incluir serviços inativos
          </label>
        </div>
      ) : null}

      {servicesState.error ? (
        <Alert tone="error" className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{servicesState.error}</span>
            <Button variant="secondary" onClick={servicesState.reload}>
              Tentar novamente
            </Button>
          </div>
        </Alert>
      ) : null}

      {servicesState.isLoading && !servicesState.data ? (
        <LoadingState label="Carregando serviços..." />
      ) : services.length === 0 ? (
        <EmptyState
          icon={<Scissors aria-hidden="true" className="size-5" />}
          title="Nenhum serviço cadastrado"
          description={
            canManage
              ? 'Cadastre os serviços oferecidos pelo petshop para usar na agenda e no PDV.'
              : 'Peça ao administrador para cadastrar os serviços do petshop.'
          }
          action={
            canManage ? (
              <Button onClick={() => setFormModal({ service: null })}>
                <Plus aria-hidden="true" className="size-4" />
                Novo serviço
              </Button>
            ) : undefined
          }
        />
      ) : (
        <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {services.map((service) => (
            <article
              key={service.id}
              className="flex flex-col rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-5"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="text-body-strong font-semibold text-ink">{service.name}</h2>
                  <p className="mt-1 inline-flex items-center gap-1.5 text-micro text-ink-tertiary">
                    <Clock aria-hidden="true" className="size-3.5" />
                    {service.estimated_duration_minutes} min
                  </p>
                </div>
                <Badge tone={service.is_active ? 'success' : 'neutral'}>
                  {service.is_active ? 'Ativo' : 'Inativo'}
                </Badge>
              </div>

              <dl className="mt-4 grid grid-cols-3 gap-2 rounded-[var(--radius-control)] bg-elevated p-3">
                {[
                  ['Pequeno', service.price_small],
                  ['Médio', service.price_medium],
                  ['Grande', service.price_large],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-nano uppercase tracking-[0.3px] text-ink-tertiary">{label}</dt>
                    <dd className="mt-0.5 text-caption font-semibold text-ink">
                      {formatCurrency(value)}
                    </dd>
                  </div>
                ))}
              </dl>

              {canManage ? (
                <div className="mt-4 flex flex-wrap gap-2">
                  <Button variant="secondary" onClick={() => setFormModal({ service })} disabled={busyId === service.id}>
                    Editar
                  </Button>
                  <Button
                    variant={service.is_active ? 'danger' : 'secondary'}
                    onClick={() => void toggleService(service)}
                    disabled={busyId === service.id}
                  >
                    {busyId === service.id ? (
                      <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
                    ) : null}
                    {service.is_active ? 'Desativar' : 'Reativar'}
                  </Button>
                </div>
              ) : null}
            </article>
          ))}
        </section>
      )}

      {servicesState.data ? (
        <Pagination
          page={page}
          pageSize={PAGE_SIZE}
          total={servicesState.data.total}
          onPageChange={setPage}
        />
      ) : null}

      {formModal ? (
        <ServiceFormModal
          service={formModal.service}
          onClose={() => setFormModal(null)}
          onSaved={() => {
            setFeedback({
              tone: 'success',
              message: formModal.service ? 'Serviço atualizado com sucesso.' : 'Serviço cadastrado com sucesso.',
            })
            servicesState.reload()
          }}
        />
      ) : null}
    </div>
  )
}
