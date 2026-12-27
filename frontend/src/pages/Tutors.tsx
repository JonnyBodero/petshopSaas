import { useState, type FormEvent } from 'react'
import {
  History,
  LoaderCircle,
  Mail,
  PawPrint,
  Phone,
  Plus,
  Search,
  UserPlus,
  UsersRound,
} from 'lucide-react'
import { parseApiError } from '../api/errors'
import {
  PET_SIZE_LABELS,
  createPet,
  createTutor,
  deactivatePet,
  deactivateTutor,
  getPetHistory,
  getTutorHistory,
  listTutorPets,
  listTutors,
  reactivatePet,
  reactivateTutor,
  updatePet,
  updateTutor,
  type HistoryItem,
  type Pet,
  type PetPayload,
  type PetSize,
  type Tutor,
  type TutorPayload,
} from '../api/tutors'
import { AUXILIARY_APIS } from '../api/references'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import {
  SelectInput,
  TextAreaInput,
  TextInput,
  controlClass,
} from '../components/ui/Form'
import { LoadingState } from '../components/ui/LoadingState'
import { Modal } from '../components/ui/Modal'
import { PageHeader } from '../components/ui/PageHeader'
import { Pagination } from '../components/ui/Pagination'
import { QuickCreateModal } from '../components/ui/QuickCreateModal'
import { QuickSelect } from '../components/ui/QuickSelect'
import { useAsyncData } from '../hooks/useAsyncData'
import { useReferenceCatalog } from '../hooks/useReferenceCatalog'
import {
  formatCurrency,
  formatDate,
  formatDateTime,
  formatDecimal,
  formatDecimalInput,
  normalizeMoneyInput,
} from '../lib/format'

const PAGE_SIZE = 20
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function TutorFormModal({
  tutor,
  onClose,
  onSaved,
}: {
  tutor: Tutor | null
  onClose: () => void
  onSaved: () => void
}) {
  const [name, setName] = useState(tutor?.name ?? '')
  const [phone, setPhone] = useState(tutor?.phone ?? '')
  const [email, setEmail] = useState(tutor?.email ?? '')
  const [notes, setNotes] = useState(tutor?.notes ?? '')
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const errors: Record<string, string> = {}
    if (!name.trim()) errors.name = 'Informe o nome do tutor.'
    if (email.trim() && !EMAIL_PATTERN.test(email.trim())) errors.email = 'Informe um e-mail válido.'
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return

    const payload: TutorPayload = {
      name: name.trim(),
      phone: phone.trim() || null,
      email: email.trim() || null,
      notes: notes.trim() || null,
    }
    setIsSubmitting(true)
    try {
      if (tutor) {
        await updateTutor(tutor.id, payload)
      } else {
        await createTutor(payload)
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
      title={tutor ? 'Editar tutor' : 'Novo tutor'}
      description={tutor ? 'Atualize os dados de contato e observações.' : 'Cadastre o responsável pelos pets do petshop.'}
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <TextInput
          label="Nome"
          value={name}
          onChange={(event) => setName(event.target.value)}
          error={fieldErrors.name || undefined}
          placeholder="Ex.: João da Silva"
          required
          disabled={isSubmitting}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextInput
            label="Telefone"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            error={fieldErrors.phone || undefined}
            placeholder="+5511999999999"
            disabled={isSubmitting}
          />
          <TextInput
            label="E-mail"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            error={fieldErrors.email || undefined}
            placeholder="tutor@example.com"
            disabled={isSubmitting}
          />
        </div>
        <TextAreaInput
          label="Observações"
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          error={fieldErrors.notes || undefined}
          placeholder="Preferências de contato, informações importantes..."
          disabled={isSubmitting}
        />
        {formError ? <Alert tone="error">{formError}</Alert> : null}
        <div className="flex flex-wrap justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose} disabled={isSubmitting}>
            Cancelar
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Salvando...' : tutor ? 'Salvar alterações' : 'Cadastrar tutor'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function PetFormModal({
  tutorId,
  pet,
  onClose,
  onSaved,
}: {
  tutorId: string
  pet: Pet | null
  onClose: () => void
  onSaved: () => void
}) {
  const [name, setName] = useState(pet?.name ?? '')
  const [speciesId, setSpeciesId] = useState(pet?.species_id ?? '')
  const [breedId, setBreedId] = useState(pet?.breed_id ?? '')
  const [size, setSize] = useState<PetSize | ''>(pet?.size ?? '')
  const [birthDate, setBirthDate] = useState(pet?.birth_date ?? '')
  const [weightKg, setWeightKg] = useState(formatDecimalInput(pet?.weight_kg))
  const [healthNotes, setHealthNotes] = useState(pet?.health_notes ?? '')
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [quickCreate, setQuickCreate] = useState<'species' | 'breed' | null>(null)

  const speciesCatalog = useReferenceCatalog(AUXILIARY_APIS.petSpecies)
  const breedsCatalog = useReferenceCatalog(AUXILIARY_APIS.petBreeds, {
    speciesId,
    enabled: Boolean(speciesId),
  })

  const speciesOptions = speciesCatalog.items
  const breedOptions = breedsCatalog.items

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const errors: Record<string, string> = {}
    if (!name.trim()) errors.name = 'Informe o nome do pet.'
    if (!speciesId) errors.species_id = 'Selecione ou cadastre uma espécie.'
    if (!size) errors.size = 'Selecione o porte.'
    let normalizedWeight: string | null = null
    if (weightKg.trim()) {
      normalizedWeight = normalizeMoneyInput(weightKg)
      if (!normalizedWeight) {
        errors.weight_kg = 'Peso inválido. Use vírgula ou ponto com até duas casas decimais.'
      }
    }
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return

    const payload: PetPayload = {
      name: name.trim(),
      species_id: speciesId,
      breed_id: breedId || null,
      size: size as PetSize,
      birth_date: birthDate || null,
      weight_kg: normalizedWeight,
      health_notes: healthNotes.trim() || null,
    }
    setIsSubmitting(true)
    try {
      if (pet) {
        await updatePet(pet.id, payload)
      } else {
        await createPet(tutorId, payload)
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
    <>
      <Modal
        open
        onClose={onClose}
        title={pet ? 'Editar pet' : 'Novo pet'}
        description="Dados usados em agenda, histórico e cálculo de preços por porte."
        size="lg"
      >
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <TextInput
              label="Nome"
              value={name}
              onChange={(event) => setName(event.target.value)}
              error={fieldErrors.name || undefined}
              placeholder="Ex.: Rex"
              required
              disabled={isSubmitting}
            />
            <QuickSelect
              label="Espécie"
              value={speciesId}
              onChange={(value) => {
                setSpeciesId(value)
                setBreedId('')
                setFieldErrors((current) => ({ ...current, species_id: '', species: '', breed_id: '' }))
              }}
              options={speciesOptions}
              placeholder={speciesCatalog.isLoading ? 'Carregando espécies...' : 'Selecione a espécie'}
              error={fieldErrors.species_id || fieldErrors.species || undefined}
              disabled={isSubmitting}
              onQuickAdd={() => setQuickCreate('species')}
              quickAddLabel="Cadastrar nova espécie"
              required
            />
            <QuickSelect
              label="Raça"
              value={breedId}
              onChange={(value) => {
                setBreedId(value)
                setFieldErrors((current) => ({ ...current, breed_id: '', breed: '' }))
              }}
              options={breedOptions}
              placeholder={
                !speciesId
                  ? 'Selecione uma espécie primeiro'
                  : breedsCatalog.isLoading
                    ? 'Carregando raças...'
                    : 'Selecione a raça (opcional)'
              }
              error={fieldErrors.breed_id || fieldErrors.breed || undefined}
              hint={!speciesId ? 'Escolha a espécie primeiro' : undefined}
              disabled={!speciesId || isSubmitting || breedsCatalog.isLoading}
              quickAddDisabled={!speciesId}
              onQuickAdd={() => setQuickCreate('breed')}
              quickAddLabel="Cadastrar nova raça"
            />
            <SelectInput
              label="Porte"
              value={size}
              onChange={(event) => setSize(event.target.value as PetSize | '')}
              error={fieldErrors.size || undefined}
              required
              disabled={isSubmitting}
            >
              <option value="">Selecione o porte</option>
              <option value="small">Pequeno</option>
              <option value="medium">Médio</option>
              <option value="large">Grande</option>
            </SelectInput>
            <TextInput
              label="Data de nascimento"
              type="date"
              value={birthDate}
              onChange={(event) => setBirthDate(event.target.value)}
              error={fieldErrors.birth_date || undefined}
              disabled={isSubmitting}
            />
            <TextInput
              label="Peso (kg)"
              inputMode="decimal"
              value={weightKg}
              onChange={(event) => setWeightKg(event.target.value)}
              error={fieldErrors.weight_kg || undefined}
              placeholder="Ex.: 12,50"
              disabled={isSubmitting}
            />
          </div>
          <TextAreaInput
            label="Observações de saúde"
            value={healthNotes}
            onChange={(event) => setHealthNotes(event.target.value)}
            error={fieldErrors.health_notes || undefined}
            placeholder="Alergias, medicações, cuidados especiais..."
            disabled={isSubmitting}
          />
          {speciesCatalog.error ? (
            <Alert tone="error">
              Não foi possível carregar as espécies: {speciesCatalog.error}
            </Alert>
          ) : null}
          {breedsCatalog.error ? (
            <Alert tone="error">Não foi possível carregar as raças: {breedsCatalog.error}</Alert>
          ) : null}
          {formError ? <Alert tone="error">{formError}</Alert> : null}
          <div className="flex flex-wrap justify-end gap-2 pt-1">
            <Button variant="secondary" onClick={onClose} disabled={isSubmitting}>
              Cancelar
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Salvando...' : pet ? 'Salvar alterações' : 'Cadastrar pet'}
            </Button>
          </div>
        </form>
      </Modal>

      <QuickCreateModal
        open={quickCreate === 'species'}
        title="Nova espécie"
        label="Nome da espécie"
        placeholder="Ex.: cachorro"
        onClose={() => setQuickCreate(null)}
        onCreate={(name) => speciesCatalog.create(name)}
        onCreated={(item) => {
          setSpeciesId(item.id)
          setBreedId('')
          setFieldErrors((errors) => ({ ...errors, species_id: '', species: '' }))
        }}
      />
      <QuickCreateModal
        open={quickCreate === 'breed'}
        title="Nova raça"
        label="Nome da raça"
        placeholder="Ex.: SRD"
        onClose={() => setQuickCreate(null)}
        onCreate={(breedName) =>
          breedsCatalog.create({ name: breedName, species_id: speciesId })
        }
        onCreated={(item) => {
          setBreedId(item.id)
          setFieldErrors((errors) => ({ ...errors, breed_id: '', breed: '' }))
        }}
      />
    </>
  )
}

function HistoryModal({
  target,
  onClose,
}: {
  target: { type: 'tutor' | 'pet'; id: string; name: string }
  onClose: () => void
}) {
  const state = useAsyncData<{ items: HistoryItem[]; total: number }>(
    () =>
      target.type === 'tutor'
        ? getTutorHistory(target.id, { limit: 50 })
        : getPetHistory(target.id, { limit: 50 }),
    `${target.type}-${target.id}`,
  )

  return (
    <Modal
      open
      onClose={onClose}
      title={`Histórico de ${target.name}`}
      description="Agendamentos e vendas registrados em ordem mais recente."
      size="lg"
    >
      {state.isLoading && !state.data ? (
        <LoadingState label="Carregando histórico..." />
      ) : state.error ? (
        <Alert tone="error">{state.error}</Alert>
      ) : (state.data?.items.length ?? 0) === 0 ? (
        <EmptyState
          icon={<History aria-hidden="true" className="size-5" />}
          title="Nenhum registro no histórico"
          description="Agendamentos e vendas aparecerão aqui conforme forem realizados."
        />
      ) : (
        <ul className="divide-y divide-line">
          {state.data?.items.map((item) => (
            <li key={`${item.type}-${item.id}`} className="flex flex-wrap items-start justify-between gap-3 py-3 first:pt-0 last:pb-0">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={item.type === 'sale' ? 'accent' : 'neutral'}>
                    {item.type === 'sale' ? 'Venda' : 'Agendamento'}
                  </Badge>
                  <span className="text-caption font-semibold text-ink">{item.description}</span>
                </div>
                <p className="mt-1 text-micro text-ink-tertiary">
                  {formatDateTime(item.occurred_at)} · status: {item.status}
                </p>
              </div>
              {item.amount ? (
                <span className="text-caption font-semibold text-ink">
                  {formatCurrency(item.amount)}
                </span>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </Modal>
  )
}

function PetsModal({ tutor, onClose }: { tutor: Tutor; onClose: () => void }) {
  const [includeInactive, setIncludeInactive] = useState(false)
  const [petModal, setPetModal] = useState<{ pet: Pet | null } | null>(null)
  const [historyTarget, setHistoryTarget] = useState<{ type: 'pet'; id: string; name: string } | null>(null)
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; message: string } | null>(null)
  const [busyPetId, setBusyPetId] = useState<string | null>(null)

  const petsState = useAsyncData(
    () => listTutorPets(tutor.id, { include_inactive: includeInactive, limit: 100 }),
    `${tutor.id}-${includeInactive}`,
  )

  async function togglePet(pet: Pet) {
    setBusyPetId(pet.id)
    setFeedback(null)
    try {
      if (pet.is_active) {
        await deactivatePet(pet.id)
        setFeedback({ tone: 'success', message: `${pet.name} foi desativado.` })
      } else {
        await reactivatePet(pet.id)
        setFeedback({ tone: 'success', message: `${pet.name} foi reativado.` })
      }
      petsState.reload()
    } catch (error: unknown) {
      setFeedback({ tone: 'error', message: parseApiError(error).message })
    } finally {
      setBusyPetId(null)
    }
  }

  const pets = petsState.data?.items ?? []

  return (
    <>
      <Modal
        open
        onClose={onClose}
        title={`Pets de ${tutor.name}`}
        description="Cadastre, edite e acompanhe o histórico dos pets do tutor."
        size="xl"
      >
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 text-caption text-ink-secondary">
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(event) => setIncludeInactive(event.target.checked)}
              className="size-5 accent-[var(--accent)]"
            />
            Incluir inativos
          </label>
          <Button onClick={() => setPetModal({ pet: null })}>
            <Plus aria-hidden="true" className="size-4" />
            Novo pet
          </Button>
        </div>

        {feedback ? (
          <Alert tone={feedback.tone} className="mb-4">
            {feedback.message}
          </Alert>
        ) : null}
        {petsState.error ? (
          <Alert tone="error" className="mb-4">
            {petsState.error}
          </Alert>
        ) : null}

        {petsState.isLoading && !petsState.data ? (
          <LoadingState label="Carregando pets..." />
        ) : pets.length === 0 ? (
          <EmptyState
            icon={<PawPrint aria-hidden="true" className="size-5" />}
            title="Nenhum pet cadastrado"
            description="Adicione o primeiro pet deste tutor para usar na agenda e no PDV."
            action={
              <Button onClick={() => setPetModal({ pet: null })}>
                <Plus aria-hidden="true" className="size-4" />
                Novo pet
              </Button>
            }
          />
        ) : (
          <ul className="space-y-3">
            {pets.map((pet) => (
              <li
                key={pet.id}
                className="rounded-[var(--radius-control)] border border-line bg-elevated p-3.5"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-caption font-semibold text-ink">{pet.name}</span>
                      <Badge tone={pet.is_active ? 'success' : 'neutral'}>
                        {pet.is_active ? 'Ativo' : 'Inativo'}
                      </Badge>
                    </div>
                    <p className="mt-1 text-micro text-ink-secondary">
                      {pet.species}
                      {pet.breed ? ` · ${pet.breed}` : ''} · Porte {PET_SIZE_LABELS[pet.size]}
                      {pet.birth_date ? ` · Nascimento ${formatDate(pet.birth_date)}` : ''}
                      {pet.weight_kg ? ` · ${formatDecimal(pet.weight_kg)} kg` : ''}
                    </p>
                    {pet.health_notes ? (
                      <p className="mt-1 text-micro text-ink-tertiary">{pet.health_notes}</p>
                    ) : null}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button variant="secondary" onClick={() => setPetModal({ pet })} disabled={busyPetId === pet.id}>
                      Editar
                    </Button>
                    <Button
                      variant="ghost"
                      onClick={() => setHistoryTarget({ type: 'pet', id: pet.id, name: pet.name })}
                      disabled={busyPetId === pet.id}
                    >
                      Histórico
                    </Button>
                    <Button
                      variant={pet.is_active ? 'danger' : 'secondary'}
                      onClick={() => void togglePet(pet)}
                      disabled={busyPetId === pet.id}
                    >
                      {busyPetId === pet.id ? (
                        <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
                      ) : null}
                      {pet.is_active ? 'Desativar' : 'Reativar'}
                    </Button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Modal>

      {petModal ? (
        <PetFormModal
          tutorId={tutor.id}
          pet={petModal.pet}
          onClose={() => setPetModal(null)}
          onSaved={() => {
            setFeedback({
              tone: 'success',
              message: petModal.pet ? 'Pet atualizado com sucesso.' : 'Pet cadastrado com sucesso.',
            })
            petsState.reload()
          }}
        />
      ) : null}

      {historyTarget ? (
        <HistoryModal target={historyTarget} onClose={() => setHistoryTarget(null)} />
      ) : null}
    </>
  )
}

export function Tutors() {
  const [searchInput, setSearchInput] = useState('')
  const [query, setQuery] = useState('')
  const [includeInactive, setIncludeInactive] = useState(false)
  const [page, setPage] = useState(1)
  const [tutorModal, setTutorModal] = useState<{ tutor: Tutor | null } | null>(null)
  const [petsTutor, setPetsTutor] = useState<Tutor | null>(null)
  const [historyTarget, setHistoryTarget] = useState<{ type: 'tutor'; id: string; name: string } | null>(null)
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; message: string } | null>(null)
  const [busyTutorId, setBusyTutorId] = useState<string | null>(null)

  const tutorsState = useAsyncData(
    () =>
      listTutors({
        q: query || undefined,
        include_inactive: includeInactive,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      }),
    `${query}-${includeInactive}-${page}`,
  )

  async function toggleTutor(tutor: Tutor) {
    setBusyTutorId(tutor.id)
    setFeedback(null)
    try {
      if (tutor.is_active) {
        await deactivateTutor(tutor.id)
        setFeedback({ tone: 'success', message: `${tutor.name} foi desativado.` })
      } else {
        await reactivateTutor(tutor.id)
        setFeedback({ tone: 'success', message: `${tutor.name} foi reativado.` })
      }
      tutorsState.reload()
    } catch (error: unknown) {
      setFeedback({ tone: 'error', message: parseApiError(error).message })
    } finally {
      setBusyTutorId(null)
    }
  }

  const tutors = tutorsState.data?.items ?? []

  return (
    <div>
      <PageHeader
        title="Tutores e pets"
        description="Cadastre tutores, mantenha os dados de contato atualizados e gerencie os pets de cada cliente."
        actions={
          <Button onClick={() => setTutorModal({ tutor: null })}>
            <UserPlus aria-hidden="true" className="size-4" />
            Novo tutor
          </Button>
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

      <section className="mb-5 rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-5">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            setQuery(searchInput.trim())
            setPage(1)
          }}
          className="flex flex-col gap-3 md:flex-row md:items-end"
        >
          <div className="min-w-0 flex-1">
            <label htmlFor="tutor-search" className="mb-1.5 block text-caption font-semibold text-ink">
              Buscar tutores
            </label>
            <div className="relative">
              <Search
                aria-hidden="true"
                className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-ink-tertiary"
              />
              <input
                id="tutor-search"
                type="search"
                value={searchInput}
                onChange={(event) => {
                  setSearchInput(event.target.value)
                  if (!event.target.value) {
                    setQuery('')
                    setPage(1)
                  }
                }}
                placeholder="Nome, telefone ou e-mail"
                className={`${controlClass(false)} pl-10`}
              />
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-[var(--radius-control)] border border-line bg-elevated px-3 text-caption text-ink-secondary">
              <input
                type="checkbox"
                checked={includeInactive}
                onChange={(event) => {
                  setIncludeInactive(event.target.checked)
                  setPage(1)
                }}
                className="size-5 accent-[var(--accent)]"
              />
              Incluir inativos
            </label>
            <Button type="submit" variant="secondary">
              Buscar
            </Button>
          </div>
        </form>
      </section>

      {tutorsState.error ? (
        <Alert tone="error" className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{tutorsState.error}</span>
            <Button variant="secondary" onClick={tutorsState.reload}>
              Tentar novamente
            </Button>
          </div>
        </Alert>
      ) : null}

      {tutorsState.isLoading && !tutorsState.data ? (
        <LoadingState label="Carregando tutores..." />
      ) : tutors.length === 0 ? (
        <EmptyState
          icon={<UsersRound aria-hidden="true" className="size-5" />}
          title={query ? 'Nenhum tutor encontrado' : 'Nenhum tutor cadastrado'}
          description={
            query
              ? 'Tente buscar por outro nome, telefone ou e-mail.'
              : 'Cadastre o primeiro tutor para vincular pets, agendamentos e vendas.'
          }
          action={
            <Button onClick={() => setTutorModal({ tutor: null })}>
              <UserPlus aria-hidden="true" className="size-4" />
              Novo tutor
            </Button>
          }
        />
      ) : (
        <section className="space-y-3">
          {tutors.map((tutor) => (
            <article
              key={tutor.id}
              className="rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-5"
            >
              <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                <div className="flex min-w-0 flex-1 items-start gap-3.5">
                  <span
                    aria-hidden="true"
                    className="inline-flex size-11 shrink-0 items-center justify-center rounded-full bg-accent/12 text-caption font-bold text-accent"
                  >
                    {tutor.name
                      .split(/\s+/)
                      .filter(Boolean)
                      .slice(0, 2)
                      .map((part) => part[0]?.toUpperCase())
                      .join('')}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-body-strong font-semibold text-ink">{tutor.name}</h2>
                      <Badge tone={tutor.is_active ? 'success' : 'neutral'}>
                        {tutor.is_active ? 'Ativo' : 'Inativo'}
                      </Badge>
                    </div>
                    <div className="mt-1.5 flex flex-wrap gap-x-5 gap-y-1 text-caption text-ink-secondary">
                      {tutor.phone ? (
                        <span className="inline-flex items-center gap-1.5">
                          <Phone aria-hidden="true" className="size-4 text-ink-tertiary" />
                          {tutor.phone}
                        </span>
                      ) : null}
                      {tutor.email ? (
                        <span className="inline-flex items-center gap-1.5">
                          <Mail aria-hidden="true" className="size-4 text-ink-tertiary" />
                          {tutor.email}
                        </span>
                      ) : null}
                      {!tutor.phone && !tutor.email ? (
                        <span className="text-ink-tertiary">Sem contato cadastrado</span>
                      ) : null}
                    </div>
                    {tutor.notes ? (
                      <p className="mt-2 rounded-[var(--radius-control)] bg-elevated px-3 py-2 text-micro text-ink-secondary">
                        {tutor.notes}
                      </p>
                    ) : null}
                  </div>
                </div>

                <div className="flex flex-wrap gap-2 lg:justify-end">
                  <Button variant="secondary" onClick={() => setTutorModal({ tutor })} disabled={busyTutorId === tutor.id}>
                    Editar
                  </Button>
                  <Button variant="secondary" onClick={() => setPetsTutor(tutor)} disabled={busyTutorId === tutor.id}>
                    <PawPrint aria-hidden="true" className="size-4" />
                    Pets
                  </Button>
                  <Button
                    variant="ghost"
                    onClick={() => setHistoryTarget({ type: 'tutor', id: tutor.id, name: tutor.name })}
                    disabled={busyTutorId === tutor.id}
                  >
                    Histórico
                  </Button>
                  <Button
                    variant={tutor.is_active ? 'danger' : 'secondary'}
                    onClick={() => void toggleTutor(tutor)}
                    disabled={busyTutorId === tutor.id}
                  >
                    {busyTutorId === tutor.id ? (
                      <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
                    ) : null}
                    {tutor.is_active ? 'Desativar' : 'Reativar'}
                  </Button>
                </div>
              </div>
            </article>
          ))}

          {tutorsState.data ? (
            <Pagination
              page={page}
              pageSize={PAGE_SIZE}
              total={tutorsState.data.total}
              onPageChange={setPage}
            />
          ) : null}
        </section>
      )}

      {tutorModal ? (
        <TutorFormModal
          tutor={tutorModal.tutor}
          onClose={() => setTutorModal(null)}
          onSaved={() => {
            setFeedback({
              tone: 'success',
              message: tutorModal.tutor ? 'Tutor atualizado com sucesso.' : 'Tutor cadastrado com sucesso.',
            })
            tutorsState.reload()
          }}
        />
      ) : null}

      {petsTutor ? <PetsModal tutor={petsTutor} onClose={() => setPetsTutor(null)} /> : null}

      {historyTarget ? (
        <HistoryModal target={historyTarget} onClose={() => setHistoryTarget(null)} />
      ) : null}
    </div>
  )
}
