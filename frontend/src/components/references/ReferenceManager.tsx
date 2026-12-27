import { useState } from 'react'
import { LoaderCircle, Plus, Trash2 } from 'lucide-react'
import { parseApiError } from '../../api/errors'
import { AUXILIARY_APIS, type AuxiliaryApiKey, type ReferenceItem } from '../../api/references'
import { useReferenceCatalog } from '../../hooks/useReferenceCatalog'
import { Alert } from '../ui/Alert'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { ConfirmDialog } from '../ui/ConfirmDialog'
import { EmptyState } from '../ui/EmptyState'
import { SelectInput } from '../ui/Form'
import { LoadingState } from '../ui/LoadingState'
import { Modal } from '../ui/Modal'
import { PageHeader } from '../ui/PageHeader'
import { ReferenceNameForm } from './ReferenceNameForm'

interface ReferenceManagerProps {
  title: string
  description: string
  label: string
  placeholder: string
  apiKey: AuxiliaryApiKey
  canManage: boolean
  speciesMode?: boolean
}

export function ReferenceManager({
  title,
  description,
  label,
  placeholder,
  apiKey,
  canManage,
  speciesMode = false,
}: ReferenceManagerProps) {
  const [includeInactive, setIncludeInactive] = useState(false)
  const [speciesFilter, setSpeciesFilter] = useState('')
  const [formModal, setFormModal] = useState<{ item: ReferenceItem | null } | null>(null)
  const [formSpeciesId, setFormSpeciesId] = useState('')
  const [speciesError, setSpeciesError] = useState<string | undefined>(undefined)
  const [deleteTarget, setDeleteTarget] = useState<ReferenceItem | null>(null)
  const [isDeleting, setIsDeleting] = useState(false)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; message: string } | null>(null)

  const api = AUXILIARY_APIS[apiKey]
  const speciesCatalog = useReferenceCatalog(AUXILIARY_APIS.petSpecies, {
    enabled: speciesMode,
  })
  const catalog = useReferenceCatalog(api, {
    includeInactive: canManage && includeInactive,
    speciesId: speciesMode ? speciesFilter : undefined,
  })

  const speciesNameById = new Map(
    speciesCatalog.items.map((species) => [species.id, species.name]),
  )

  function openCreate() {
    setSpeciesError(undefined)
    setFormSpeciesId(speciesFilter || speciesCatalog.items[0]?.id || '')
    setFormModal({ item: null })
  }

  function openEdit(item: ReferenceItem) {
    setSpeciesError(undefined)
    setFormSpeciesId(item.species_id || speciesFilter || speciesCatalog.items[0]?.id || '')
    setFormModal({ item })
  }

  async function toggleActive(item: ReferenceItem) {
    if (!canManage) return
    setBusyId(item.id)
    setFeedback(null)
    try {
      if (item.is_active) {
        await catalog.deactivate(item.id)
        setFeedback({ tone: 'success', message: `"${item.name}" foi desativado.` })
      } else {
        await catalog.reactivate(item.id)
        setFeedback({ tone: 'success', message: `"${item.name}" foi reativado.` })
      }
    } catch (error: unknown) {
      setFeedback({ tone: 'error', message: parseApiError(error).message })
    } finally {
      setBusyId(null)
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return
    const target = deleteTarget
    setIsDeleting(true)
    setFeedback(null)
    try {
      await catalog.remove(target.id)
      setDeleteTarget(null)
      setFeedback({ tone: 'success', message: `"${target.name}" foi excluído.` })
    } catch (error: unknown) {
      setDeleteTarget(null)
      setFeedback({ tone: 'error', message: parseApiError(error).message })
    } finally {
      setIsDeleting(false)
    }
  }

  return (
    <div>
      <PageHeader
        title={title}
        description={description}
        actions={
          canManage ? (
            <Button
              onClick={openCreate}
              disabled={speciesMode && speciesCatalog.items.length === 0}
            >
              <Plus aria-hidden="true" className="size-4" />
              Novo cadastro
            </Button>
          ) : undefined
        }
      />

      {!canManage ? (
        <Alert tone="info" className="mb-4">
          Seu perfil tem acesso somente leitura a esta tabela auxiliar.
        </Alert>
      ) : null}

      {feedback ? (
        <Alert tone={feedback.tone} className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{feedback.message}</span>
            <Button
              variant="ghost"
              onClick={() => setFeedback(null)}
              className="min-h-11 px-3 text-micro"
            >
              Fechar
            </Button>
          </div>
        </Alert>
      ) : null}

      <div className="mb-4 flex flex-wrap items-center gap-3">
        {canManage ? (
          <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-[var(--radius-control)] border border-line bg-card px-3 text-caption text-ink-secondary">
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(event) => setIncludeInactive(event.target.checked)}
              className="size-5 accent-[var(--accent)]"
            />
            Incluir inativos
          </label>
        ) : null}
        {speciesMode ? (
          <div className="w-full sm:w-64">
            <SelectInput
              label="Filtrar por espécie"
              value={speciesFilter}
              onChange={(event) => setSpeciesFilter(event.target.value)}
            >
              <option value="">Todas as espécies</option>
              {speciesCatalog.items.map((species) => (
                <option key={species.id} value={species.id}>
                  {species.name}
                </option>
              ))}
            </SelectInput>
          </div>
        ) : null}
      </div>

      {speciesMode && canManage && speciesCatalog.items.length === 0 ? (
        <Alert tone="info" className="mb-4">
          Cadastre uma espécie na tela de Espécies antes de criar raças.
        </Alert>
      ) : null}

      {catalog.error ? (
        <Alert tone="error" className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{catalog.error}</span>
            <Button variant="secondary" onClick={catalog.reload}>
              Tentar novamente
            </Button>
          </div>
        </Alert>
      ) : null}

      {catalog.isLoading && catalog.items.length === 0 ? (
        <LoadingState label="Carregando cadastros..." />
      ) : catalog.items.length === 0 ? (
        <EmptyState
          icon={<Plus aria-hidden="true" className="size-5" />}
          title="Nenhum cadastro encontrado"
          description={
            canManage
              ? 'Cadastre o primeiro item para começar a usar esta tabela auxiliar.'
              : 'Ainda não há itens cadastrados nesta tabela auxiliar.'
          }
          action={
            canManage && !(speciesMode && speciesCatalog.items.length === 0) ? (
              <Button onClick={openCreate}>
                <Plus aria-hidden="true" className="size-4" />
                Novo cadastro
              </Button>
            ) : undefined
          }
        />
      ) : (
        <section className="space-y-3">
          {catalog.items.map((item) => (
            <article
              key={item.id}
              className="rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-body-strong font-semibold text-ink">{item.name}</h2>
                    <Badge tone={item.is_active ? 'success' : 'neutral'}>
                      {item.is_active ? 'Ativo' : 'Inativo'}
                    </Badge>
                  </div>
                  {speciesMode && item.species_id ? (
                    <p className="mt-1 text-micro text-ink-tertiary">
                      Espécie: {speciesNameById.get(item.species_id) ?? item.species_id}
                    </p>
                  ) : null}
                </div>
                {canManage ? (
                  <div className="flex flex-wrap gap-2">
                    <Button
                      variant="secondary"
                      onClick={() => openEdit(item)}
                      disabled={busyId === item.id}
                    >
                      Editar
                    </Button>
                    <Button
                      variant={item.is_active ? 'danger' : 'secondary'}
                      onClick={() => void toggleActive(item)}
                      disabled={busyId === item.id}
                    >
                      {busyId === item.id ? (
                        <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
                      ) : null}
                      {item.is_active ? 'Desativar' : 'Reativar'}
                    </Button>
                    <Button
                      variant="ghost"
                      onClick={() => setDeleteTarget(item)}
                      disabled={busyId === item.id}
                    >
                      <Trash2 aria-hidden="true" className="size-4" />
                      Excluir
                    </Button>
                  </div>
                ) : null}
              </div>
            </article>
          ))}
        </section>
      )}

      {formModal ? (
        <Modal
          open
          onClose={() => setFormModal(null)}
          title={formModal.item ? 'Editar cadastro' : 'Novo cadastro'}
          description={
            formModal.item
              ? 'Atualize o nome do registro auxiliar.'
              : speciesMode
                ? 'Selecione a espécie e informe o nome da raça.'
                : 'O registro ficará disponível nos formulários e combos do sistema.'
          }
        >
          <ReferenceNameForm
            key={formModal.item?.id ?? 'new'}
            label={label}
            placeholder={placeholder}
            initialName={formModal.item?.name ?? ''}
            submitLabel={formModal.item ? 'Salvar alterações' : 'Cadastrar'}
            onCancel={() => setFormModal(null)}
            extraFields={
              speciesMode ? (
                <SelectInput
                  label="Espécie"
                  value={formSpeciesId}
                  onChange={(event) => {
                    setFormSpeciesId(event.target.value)
                    setSpeciesError(undefined)
                  }}
                  error={speciesError}
                  required
                >
                  <option value="">Selecione a espécie</option>
                  {speciesCatalog.items.map((species) => (
                    <option key={species.id} value={species.id}>
                      {species.name}
                    </option>
                  ))}
                </SelectInput>
              ) : undefined
            }
            onSubmit={async (name) => {
              if (speciesMode) {
                if (!formSpeciesId) {
                  setSpeciesError('Selecione a espécie.')
                  throw new Error('Selecione a espécie.')
                }
                if (formModal.item) {
                  await catalog.update(formModal.item.id, {
                    name,
                    species_id: formSpeciesId,
                  })
                } else {
                  await catalog.create({ name, species_id: formSpeciesId })
                }
              } else if (formModal.item) {
                await catalog.update(formModal.item.id, { name })
              } else {
                await catalog.create(name)
              }
              setFormModal(null)
              setFeedback({
                tone: 'success',
                message: formModal.item
                  ? 'Registro atualizado com sucesso.'
                  : 'Registro cadastrado com sucesso.',
              })
            }}
          />
        </Modal>
      ) : null}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Excluir cadastro?"
        description={
          deleteTarget
            ? `"${deleteTarget.name}" será excluído permanentemente. Registros em uso não podem ser excluídos.`
            : ''
        }
        confirmLabel="Excluir"
        cancelLabel="Manter"
        tone="danger"
        isLoading={isDeleting}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void confirmDelete()}
      />
    </div>
  )
}
