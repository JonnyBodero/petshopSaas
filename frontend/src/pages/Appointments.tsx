import { useState, type FormEvent } from 'react'
import {
  CalendarDays,
  Clock,
  LoaderCircle,
  Phone,
  Plus,
  UserRound,
} from 'lucide-react'
import {
  APPOINTMENT_STATUS_LABELS,
  APPOINTMENT_TRANSITIONS,
  createAppointment,
  listAppointments,
  updateAppointment,
  updateAppointmentStatus,
  type Appointment,
  type AppointmentStatus,
  type AppointmentUpdatePayload,
} from '../api/appointments'
import { cacheProfessionals, getCachedProfessionals, listUsers, type ProfessionalSummary } from '../api/users'
import { parseApiError } from '../api/errors'
import { listServices } from '../api/services'
import { listTutorPets, listTutors } from '../api/tutors'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { ConfirmDialog } from '../components/ui/ConfirmDialog'
import { EmptyState } from '../components/ui/EmptyState'
import { Modal } from '../components/ui/Modal'
import { PageHeader } from '../components/ui/PageHeader'
import { Pagination } from '../components/ui/Pagination'
import { SelectInput, TextAreaInput, TextInput, controlClass } from '../components/ui/Form'
import { LoadingState } from '../components/ui/LoadingState'
import { useAsyncData } from '../hooks/useAsyncData'
import { useAuth } from '../hooks/useAuth'
import {
  APPOINTMENT_STATUS_TONES,
  dateInputToIso,
  formatDate,
  formatDateTime,
  formatTime,
  isoToLocalDateTimeInputValue,
  toLocalDateString,
  toLocalDateTimeInputValue,
} from '../lib/format'

const PAGE_SIZE = 20
const STATUS_OPTIONS: AppointmentStatus[] = [
  'agendado',
  'em_atendimento',
  'concluido',
  'cancelado',
]

function CreateAppointmentModal({
  onClose,
  onCreated,
  role,
}: {
  onClose: () => void
  onCreated: () => void
  role: 'admin' | 'attendant'
}) {
  const [tutorId, setTutorId] = useState('')
  const [petId, setPetId] = useState('')
  const [serviceId, setServiceId] = useState('')
  const [professionalId, setProfessionalId] = useState('')
  const [startAt, setStartAt] = useState(() =>
    toLocalDateTimeInputValue(new Date(Date.now() + 30 * 60_000)),
  )
  const [notes, setNotes] = useState('')
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [professionals, setProfessionals] = useState<ProfessionalSummary[]>(() =>
    role === 'attendant' ? getCachedProfessionals() : [],
  )

  const base = useAsyncData(async () => {
    const [tutors, services] = await Promise.all([
      listTutors({ limit: 100 }),
      listServices({ limit: 100 }),
    ])
    if (role === 'admin') {
      const users = await listUsers({ limit: 100 })
      cacheProfessionals(users.items)
      setProfessionals(
        users.items
          .filter((user) => user.role === 'professional' && user.is_active)
          .map((user) => ({ id: user.id, name: user.name })),
      )
    }
    return { tutors: tutors.items, services: services.items }
  }, role)

  const petsState = useAsyncData(async () => {
    if (!tutorId) {
      return { items: [] }
    }
    return listTutorPets(tutorId, { limit: 100 })
  }, tutorId)

  const pets = petsState.data?.items ?? []

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const errors: Record<string, string> = {}
    if (!tutorId) errors.tutor_id = 'Selecione o tutor.'
    if (!petId) errors.pet_id = 'Selecione o pet.'
    if (!serviceId) errors.service_id = 'Selecione o serviço.'
    if (!professionalId.trim()) errors.professional_id = 'Selecione o profissional.'
    if (!startAt) errors.start_at = 'Informe data e hora de início.'
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) {
      return
    }

    const isoStart = dateInputToIso(startAt)
    if (Number.isNaN(new Date(isoStart).getTime())) {
      setFieldErrors({ start_at: 'Data/hora inválida.' })
      return
    }

    setIsSubmitting(true)
    try {
      await createAppointment({
        tutor_id: tutorId,
        pet_id: petId,
        service_id: serviceId,
        professional_id: professionalId.trim(),
        start_at: isoStart,
        notes: notes.trim() || null,
      })
      onCreated()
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
      title="Novo agendamento"
      description="Escolha tutor, pet, serviço e profissional. O horário respeita o fuso local do navegador."
      size="lg"
    >
      {base.isLoading ? (
        <LoadingState label="Carregando tutores, serviços e profissionais..." />
      ) : base.error ? (
        <Alert tone="error">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{base.error}</span>
            <Button variant="secondary" onClick={base.reload}>
              Tentar novamente
            </Button>
          </div>
        </Alert>
      ) : (
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectInput
              label="Tutor"
              value={tutorId}
              onChange={(event) => {
                setTutorId(event.target.value)
                setPetId('')
                setFieldErrors((current) => ({ ...current, tutor_id: '', pet_id: '' }))
              }}
              error={fieldErrors.tutor_id || undefined}
              required
              disabled={isSubmitting}
            >
              <option value="">Selecione o tutor</option>
              {(base.data?.tutors ?? []).map((tutor) => (
                <option key={tutor.id} value={tutor.id}>
                  {tutor.name}
                </option>
              ))}
            </SelectInput>

            <SelectInput
              label="Pet"
              value={petId}
              onChange={(event) => setPetId(event.target.value)}
              error={fieldErrors.pet_id || undefined}
              hint={petsState.isLoading ? 'Carregando...' : undefined}
              required
              disabled={!tutorId || isSubmitting || petsState.isLoading}
            >
              <option value="">
                {!tutorId
                  ? 'Selecione um tutor primeiro'
                  : pets.length === 0 && !petsState.isLoading
                    ? 'Nenhum pet ativo para este tutor'
                    : 'Selecione o pet'}
              </option>
              {pets.map((pet) => (
                <option key={pet.id} value={pet.id}>
                  {pet.name} · {pet.species}
                </option>
              ))}
            </SelectInput>

            <SelectInput
              label="Serviço"
              value={serviceId}
              onChange={(event) => setServiceId(event.target.value)}
              error={fieldErrors.service_id || undefined}
              required
              disabled={isSubmitting}
            >
              <option value="">Selecione o serviço</option>
              {(base.data?.services ?? []).map((service) => (
                <option key={service.id} value={service.id}>
                  {service.name} · {service.estimated_duration_minutes} min
                </option>
              ))}
            </SelectInput>

            {professionals.length > 0 ? (
              <SelectInput
                label="Profissional"
                value={professionalId}
                onChange={(event) => setProfessionalId(event.target.value)}
                error={fieldErrors.professional_id || undefined}
                required
                disabled={isSubmitting}
              >
                <option value="">Selecione o profissional</option>
                {professionals.map((professional) => (
                  <option key={professional.id} value={professional.id}>
                    {professional.name}
                  </option>
                ))}
              </SelectInput>
            ) : (
              <TextInput
                label="ID do profissional"
                value={professionalId}
                onChange={(event) => setProfessionalId(event.target.value)}
                error={fieldErrors.professional_id || undefined}
                hint={role === 'attendant' ? 'Solicite ao Admin ou abra a agenda como Admin uma vez' : undefined}
                placeholder="00000000-0000-0000-0000-000000000000"
                required
                disabled={isSubmitting}
              />
            )}

            <TextInput
              label="Início"
              type="datetime-local"
              value={startAt}
              onChange={(event) => setStartAt(event.target.value)}
              error={fieldErrors.start_at || undefined}
              required
              disabled={isSubmitting}
            />

            <TextInput
              label="Duração estimada"
              value={
                base.data?.services.find((service) => service.id === serviceId)
                  ? `${base.data.services.find((service) => service.id === serviceId)?.estimated_duration_minutes} minutos`
                  : 'Definida pelo serviço'
              }
              readOnly
              disabled
            />
          </div>

          <TextAreaInput
            label="Observações"
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            placeholder="Ex.: pet ansioso, alergias, preferências..."
            error={fieldErrors.notes || undefined}
            disabled={isSubmitting}
          />

          {formError ? <Alert tone="error">{formError}</Alert> : null}

          <div className="flex flex-wrap justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={onClose} disabled={isSubmitting}>
              Cancelar
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Agendando...' : 'Criar agendamento'}
            </Button>
          </div>
        </form>
      )}
    </Modal>
  )
}

function EditAppointmentModal({
  appointment,
  professionals,
  onClose,
  onSaved,
}: {
  appointment: Appointment
  professionals: ProfessionalSummary[]
  onClose: () => void
  onSaved: () => void
}) {
  const [petId, setPetId] = useState(appointment.pet_id)
  const [professionalId, setProfessionalId] = useState(appointment.professional_id)
  const [startAt, setStartAt] = useState(() =>
    isoToLocalDateTimeInputValue(appointment.start_at),
  )
  const [notes, setNotes] = useState(appointment.notes ?? '')
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const petsState = useAsyncData(
    () => listTutorPets(appointment.tutor_id, { limit: 100 }),
    appointment.tutor_id,
  )
  const pets = petsState.data?.items ?? []

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const errors: Record<string, string> = {}
    if (!petId) errors.pet_id = 'Selecione o pet.'
    if (!professionalId.trim()) errors.professional_id = 'Selecione o profissional.'
    if (!startAt) errors.start_at = 'Informe data e hora de início.'
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return

    const isoStart = dateInputToIso(startAt)
    if (Number.isNaN(new Date(isoStart).getTime())) {
      setFieldErrors({ start_at: 'Data/hora inválida.' })
      return
    }

    const payload: AppointmentUpdatePayload = {
      pet_id: petId,
      professional_id: professionalId.trim(),
      start_at: isoStart,
      notes: notes.trim() || null,
    }
    setIsSubmitting(true)
    try {
      await updateAppointment(appointment.id, payload)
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
      title="Editar agendamento"
      description="Altere pet, profissional e data/hora. Conflitos de horário e o status atual são revalidados."
      size="lg"
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <div className="rounded-[var(--radius-control)] border border-line bg-elevated px-3.5 py-3 text-caption text-ink-secondary">
          <p>
            <span className="font-semibold text-ink">Tutor:</span> {appointment.tutor.name}
          </p>
          <p className="mt-1">
            <span className="font-semibold text-ink">Serviço:</span>{' '}
            {appointment.service.name} · {appointment.duration_minutes} min
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <SelectInput
            label="Pet"
            value={petId}
            onChange={(event) => setPetId(event.target.value)}
            error={fieldErrors.pet_id || undefined}
            hint={petsState.isLoading ? 'Carregando...' : undefined}
            required
            disabled={isSubmitting || petsState.isLoading}
          >
            <option value="">Selecione o pet</option>
            {pets.map((pet) => (
              <option key={pet.id} value={pet.id}>
                {pet.name} · {pet.species}
              </option>
            ))}
          </SelectInput>

          {professionals.length > 0 ? (
            <SelectInput
              label="Profissional"
              value={professionalId}
              onChange={(event) => setProfessionalId(event.target.value)}
              error={fieldErrors.professional_id || undefined}
              required
              disabled={isSubmitting}
            >
              <option value="">Selecione o profissional</option>
              {professionals.map((professional) => (
                <option key={professional.id} value={professional.id}>
                  {professional.name}
                </option>
              ))}
            </SelectInput>
          ) : (
            <TextInput
              label="ID do profissional"
              value={professionalId}
              onChange={(event) => setProfessionalId(event.target.value)}
              error={fieldErrors.professional_id || undefined}
              placeholder="00000000-0000-0000-0000-000000000000"
              required
              disabled={isSubmitting}
            />
          )}

          <TextInput
            label="Início"
            type="datetime-local"
            value={startAt}
            onChange={(event) => setStartAt(event.target.value)}
            error={fieldErrors.start_at || undefined}
            required
            disabled={isSubmitting}
          />
        </div>

        <TextAreaInput
          label="Observações"
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          placeholder="Ex.: pet ansioso, alergias, preferências..."
          error={fieldErrors.notes || undefined}
          disabled={isSubmitting}
        />

        {petsState.error ? (
          <Alert tone="error">Não foi possível carregar os pets: {petsState.error}</Alert>
        ) : null}
        {formError ? <Alert tone="error">{formError}</Alert> : null}

        <div className="flex flex-wrap justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose} disabled={isSubmitting}>
            Cancelar
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Salvando...' : 'Salvar alterações'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export function Appointments() {
  const { user } = useAuth()
  const isProfessional = user?.role === 'professional'
  const isStaff = user?.role === 'admin' || user?.role === 'attendant'

  const [startDate, setStartDate] = useState(toLocalDateString())
  const [endDate, setEndDate] = useState('')
  const [statusFilter, setStatusFilter] = useState<'' | AppointmentStatus>('')
  const [professionalFilter, setProfessionalFilter] = useState('')
  const [page, setPage] = useState(1)
  const [createOpen, setCreateOpen] = useState(false)
  const [editTarget, setEditTarget] = useState<Appointment | null>(null)
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; message: string } | null>(null)
  const [updatingId, setUpdatingId] = useState<string | null>(null)
  const [cancelTarget, setCancelTarget] = useState<Appointment | null>(null)

  const professionalsState = useAsyncData(async () => {
    if (user?.role !== 'admin') {
      return { items: getCachedProfessionals() }
    }
    const users = await listUsers({ include_inactive: false, limit: 100 })
    cacheProfessionals(users.items)
    return {
      items: users.items
        .filter((item) => item.role === 'professional' && item.is_active)
        .map((item) => ({ id: item.id, name: item.name })),
    }
  }, `${user?.id ?? 'anon'}-agenda-professionals`)

  const professionals = professionalsState.data?.items ?? []

  const periodError = isProfessional
    ? null
    : !startDate
      ? 'Informe a data inicial.'
      : endDate && endDate < startDate
        ? 'A data final deve ser maior ou igual à data inicial.'
        : null

  const appointmentsState = useAsyncData(
    () => {
      if (periodError) {
        return Promise.resolve({
          items: [] as Appointment[],
          total: 0,
          limit: PAGE_SIZE,
          offset: 0,
        })
      }
      return listAppointments({
        ...(isProfessional
          ? {}
          : {
              data_inicial: startDate,
              ...(endDate ? { data_final: endDate } : {}),
              professional_id: professionalFilter || undefined,
            }),
        status: statusFilter || undefined,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      })
    },
    `${user?.role ?? 'anon'}-${startDate}-${endDate}-${statusFilter}-${professionalFilter}-${page}`,
  )

  async function changeStatus(appointment: Appointment, status: AppointmentStatus) {
    setUpdatingId(appointment.id)
    setFeedback(null)
    try {
      await updateAppointmentStatus(appointment.id, status)
      setFeedback({
        tone: 'success',
        message: `Agendamento de ${appointment.pet.name} atualizado para "${APPOINTMENT_STATUS_LABELS[status]}".`,
      })
      setCancelTarget(null)
      appointmentsState.reload()
    } catch (error: unknown) {
      setCancelTarget(null)
      const parsed = parseApiError(error)
      setFeedback({ tone: 'error', message: parsed.message })
    } finally {
      setUpdatingId(null)
    }
  }

  if (!user) {
    return null
  }

  const appointmentItems = appointmentsState.data?.items ?? []

  return (
    <div>
      <PageHeader
        title="Agenda"
        description={
          isProfessional
            ? 'Seus atendimentos de hoje. Atualize o status conforme o serviço avança.'
            : 'Organize os atendimentos por período, acompanhe status e evite conflitos de horário.'
        }
        actions={
          isStaff ? (
            <Button onClick={() => setCreateOpen(true)}>
              <Plus aria-hidden="true" className="size-4" />
              Novo agendamento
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

      {isProfessional ? (
        <Alert tone="info" className="mb-4">
          O perfil Profissional visualiza apenas os próprios atendimentos do dia atual.
        </Alert>
      ) : null}

      <section className="mb-5 rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-5">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {!isProfessional ? (
            <div>
              <label htmlFor="agenda-start-date" className="mb-1.5 block text-caption font-semibold text-ink">
                Data inicial
              </label>
              <input
                id="agenda-start-date"
                type="date"
                required
                value={startDate}
                aria-invalid={!startDate ? 'true' : 'false'}
                onChange={(event) => {
                  setStartDate(event.target.value)
                  setPage(1)
                }}
                className={controlClass(!startDate)}
              />
            </div>
          ) : null}

          {!isProfessional ? (
            <div>
              <label htmlFor="agenda-end-date" className="mb-1.5 block text-caption font-semibold text-ink">
                Data final
              </label>
              <input
                id="agenda-end-date"
                type="date"
                value={endDate}
                min={startDate || undefined}
                aria-invalid={periodError ? 'true' : 'false'}
                onChange={(event) => {
                  setEndDate(event.target.value)
                  setPage(1)
                }}
                className={controlClass(Boolean(periodError))}
              />
            </div>
          ) : null}

          <SelectInput
            label="Status"
            value={statusFilter}
            onChange={(event) => {
              setStatusFilter(event.target.value as '' | AppointmentStatus)
              setPage(1)
            }}
          >
            <option value="">Todos os status</option>
            {STATUS_OPTIONS.map((status) => (
              <option key={status} value={status}>
                {APPOINTMENT_STATUS_LABELS[status]}
              </option>
            ))}
          </SelectInput>

          {!isProfessional && professionals.length > 0 ? (
            <SelectInput
              label="Profissional"
              value={professionalFilter}
              onChange={(event) => {
                setProfessionalFilter(event.target.value)
                setPage(1)
              }}
            >
              <option value="">Todos os profissionais</option>
              {professionals.map((professional) => (
                <option key={professional.id} value={professional.id}>
                  {professional.name}
                </option>
              ))}
            </SelectInput>
          ) : null}

          {!isProfessional ? (
            <div className="flex items-end">
              <Button
                variant="secondary"
                onClick={() => {
                  setStartDate(toLocalDateString())
                  setEndDate('')
                  setStatusFilter('')
                  setProfessionalFilter('')
                  setPage(1)
                }}
                className="w-full sm:w-auto"
              >
                <CalendarDays aria-hidden="true" className="size-4" />
                Hoje / limpar filtros
              </Button>
            </div>
          ) : null}
        </div>
        {periodError ? (
          <p role="alert" className="mt-3 text-caption text-danger">
            {periodError}
          </p>
        ) : null}
      </section>

      {appointmentsState.error ? (
        <Alert tone="error" className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{appointmentsState.error}</span>
            <Button variant="secondary" onClick={appointmentsState.reload}>
              Tentar novamente
            </Button>
          </div>
        </Alert>
      ) : null}

      {appointmentsState.isLoading && !appointmentsState.data ? (
        <LoadingState label="Carregando agenda..." />
      ) : appointmentItems.length === 0 ? (
        <EmptyState
          icon={<CalendarDays aria-hidden="true" className="size-5" />}
          title="Nenhum agendamento encontrado"
          description={
            statusFilter || professionalFilter || endDate
              ? 'Tente ajustar os filtros para ver outros atendimentos.'
              : isProfessional
                ? 'Você não tem atendimentos atribuídos a você hoje.'
                : 'Crie um novo agendamento para começar a organizar o dia.'
          }
          action={
            isStaff ? (
              <Button onClick={() => setCreateOpen(true)}>
                <Plus aria-hidden="true" className="size-4" />
                Novo agendamento
              </Button>
            ) : undefined
          }
        />
      ) : (
        <section className="space-y-3">
          {appointmentsState.isLoading ? (
            <div className="flex items-center gap-2 text-micro text-ink-tertiary">
              <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
              Atualizando agenda...
            </div>
          ) : null}

          {appointmentItems.map((appointment) => {
            const transitions = APPOINTMENT_TRANSITIONS[appointment.status]
            const isUpdating = updatingId === appointment.id
            return (
              <article
                key={appointment.id}
                className="rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-5"
              >
                <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                  <div className="flex min-w-0 flex-1 flex-col gap-4 sm:flex-row">
                    <div className="flex shrink-0 flex-row items-center gap-3 rounded-[var(--radius-control)] bg-elevated px-3.5 py-3 sm:w-28 sm:flex-col sm:items-start sm:gap-0.5">
                      <span className="inline-flex items-center gap-1.5 text-body-strong font-semibold text-ink">
                        <Clock aria-hidden="true" className="size-4 text-accent sm:hidden" />
                        {formatTime(appointment.start_at)}
                      </span>
                      <span className="text-micro text-ink-tertiary">
                        {formatDate(appointment.start_at)} · {appointment.duration_minutes} min
                      </span>
                    </div>

                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-body-strong font-semibold text-ink">
                          {appointment.pet.name} · {appointment.service.name}
                        </h2>
                        <Badge tone={APPOINTMENT_STATUS_TONES[appointment.status]}>
                          {APPOINTMENT_STATUS_LABELS[appointment.status]}
                        </Badge>
                      </div>
                      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1.5 text-caption text-ink-secondary">
                        <span className="inline-flex items-center gap-1.5">
                          <UserRound aria-hidden="true" className="size-4 text-ink-tertiary" />
                          {appointment.tutor.name}
                        </span>
                        {appointment.tutor.phone ? (
                          <span className="inline-flex items-center gap-1.5">
                            <Phone aria-hidden="true" className="size-4 text-ink-tertiary" />
                            {appointment.tutor.phone}
                          </span>
                        ) : null}
                        <span className="text-ink-tertiary">
                          Pet: {appointment.pet.species}
                          {appointment.pet.breed ? ` · ${appointment.pet.breed}` : ''}
                        </span>
                      </div>
                      {appointment.notes ? (
                        <p className="mt-2 rounded-[var(--radius-control)] bg-elevated px-3 py-2 text-micro text-ink-secondary">
                          {appointment.notes}
                        </p>
                      ) : null}
                      <p className="mt-2 text-nano text-ink-tertiary">
                        Criado em {formatDateTime(appointment.created_at)}
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 lg:justify-end">
                    {isStaff && appointment.status === 'agendado' ? (
                      <Button
                        variant="secondary"
                        disabled={isUpdating}
                        onClick={() => setEditTarget(appointment)}
                      >
                        Editar
                      </Button>
                    ) : null}
                    {transitions.length === 0 ? (
                      <span className="text-micro text-ink-tertiary">
                        {appointment.status === 'concluido'
                          ? isProfessional
                            ? 'Atendimento concluído.'
                            : 'Concluído: disponível para venda no PDV.'
                          : 'Atendimento cancelado.'}
                      </span>
                    ) : (
                      transitions.map((transition) => {
                        const isCancel = transition.status === 'cancelado'
                        const isConclude = transition.status === 'concluido'
                        return (
                          <Button
                            key={transition.status}
                            variant={isCancel ? 'ghost' : isConclude ? 'primary' : 'secondary'}
                            disabled={isUpdating}
                            onClick={() => {
                              if (isCancel) {
                                setCancelTarget(appointment)
                              } else {
                                void changeStatus(appointment, transition.status)
                              }
                            }}
                          >
                            {isUpdating ? (
                              <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
                            ) : null}
                            {transition.label}
                          </Button>
                        )
                      })
                    )}
                  </div>
                </div>
              </article>
            )
          })}

          {appointmentsState.data ? (
            <Pagination
              page={page}
              pageSize={PAGE_SIZE}
              total={appointmentsState.data.total}
              onPageChange={setPage}
            />
          ) : null}
        </section>
      )}

      {createOpen && (user.role === 'admin' || user.role === 'attendant') ? (
        <CreateAppointmentModal
          role={user.role}
          onClose={() => setCreateOpen(false)}
          onCreated={() => {
            setFeedback({ tone: 'success', message: 'Agendamento criado com sucesso.' })
            appointmentsState.reload()
          }}
        />
      ) : null}

      {editTarget && isStaff ? (
        <EditAppointmentModal
          appointment={editTarget}
          professionals={professionals}
          onClose={() => setEditTarget(null)}
          onSaved={() => {
            setFeedback({ tone: 'success', message: 'Agendamento atualizado com sucesso.' })
            appointmentsState.reload()
          }}
        />
      ) : null}

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Cancelar agendamento?"
        description={
          cancelTarget
            ? `O agendamento de ${cancelTarget.pet.name} (${cancelTarget.service.name}) será marcado como cancelado e o horário ficará livre.`
            : ''
        }
        confirmLabel="Cancelar agendamento"
        cancelLabel="Manter agendamento"
        tone="danger"
        isLoading={Boolean(cancelTarget && updatingId === cancelTarget.id)}
        onClose={() => setCancelTarget(null)}
        onConfirm={() => {
          if (cancelTarget) {
            void changeStatus(cancelTarget, 'cancelado')
          }
        }}
      />
    </div>
  )
}
