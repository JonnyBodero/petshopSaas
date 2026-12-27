import { useState, type FormEvent } from 'react'
import {
  Check,
  Copy,
  KeyRound,
  LoaderCircle,
  ShieldCheck,
  UserPlus,
  UsersRound,
} from 'lucide-react'
import type { UserRole } from '../api/auth'
import { parseApiError } from '../api/errors'
import {
  cacheProfessionals,
  createUser,
  deactivateUser,
  listUsers,
  reactivateUser,
  resetUserPassword,
  updateUser,
  type PasswordResetResult,
  type UserRecord,
} from '../api/users'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { ConfirmDialog } from '../components/ui/ConfirmDialog'
import { EmptyState } from '../components/ui/EmptyState'
import { SelectInput, TextInput } from '../components/ui/Form'
import { LoadingState } from '../components/ui/LoadingState'
import { Modal } from '../components/ui/Modal'
import { PageHeader } from '../components/ui/PageHeader'
import { Pagination } from '../components/ui/Pagination'
import { useAsyncData } from '../hooks/useAsyncData'
import { ROLE_LABELS } from '../lib/format'

const PAGE_SIZE = 20
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function UserFormModal({
  user,
  onClose,
  onSaved,
}: {
  user: UserRecord | null
  onClose: () => void
  onSaved: () => void
}) {
  const [name, setName] = useState(user?.name ?? '')
  const [email, setEmail] = useState(user?.email ?? '')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<UserRole>(user?.role ?? 'attendant')
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const errors: Record<string, string> = {}
    if (!name.trim()) errors.name = 'Informe o nome do usuário.'
    if (!user) {
      if (!EMAIL_PATTERN.test(email.trim())) errors.email = 'Informe um e-mail válido.'
      if (password.length < 8) errors.password = 'A senha deve ter pelo menos 8 caracteres.'
    }
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return

    setIsSubmitting(true)
    try {
      if (user) {
        await updateUser(user.id, { name: name.trim(), role })
      } else {
        await createUser({
          name: name.trim(),
          email: email.trim(),
          password,
          role,
        })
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
      title={user ? 'Editar usuário' : 'Novo usuário'}
      description={
        user
          ? 'Atualize o nome ou o papel do usuário. O e-mail de login não pode ser alterado.'
          : 'Crie um acesso com papel definido. A senha inicial deve ter ao menos 8 caracteres.'
      }
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <TextInput
          label="Nome"
          value={name}
          onChange={(event) => setName(event.target.value)}
          error={fieldErrors.name || undefined}
          required
          disabled={isSubmitting}
        />
        {!user ? (
          <>
            <TextInput
              label="E-mail"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              error={fieldErrors.email || undefined}
              placeholder="usuario@example.com"
              required
              disabled={isSubmitting}
            />
            <TextInput
              label="Senha inicial"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              error={fieldErrors.password || undefined}
              hint="Mínimo de 8 caracteres"
              autoComplete="new-password"
              required
              disabled={isSubmitting}
            />
          </>
        ) : null}
        <SelectInput
          label="Papel"
          value={role}
          onChange={(event) => setRole(event.target.value as UserRole)}
          error={fieldErrors.role || undefined}
          required
          disabled={isSubmitting}
        >
          <option value="admin">Admin</option>
          <option value="attendant">Atendente</option>
          <option value="professional">Profissional</option>
        </SelectInput>
        {formError ? <Alert tone="error">{formError}</Alert> : null}
        <div className="flex flex-wrap justify-end gap-2 pt-1">
          <Button variant="secondary" onClick={onClose} disabled={isSubmitting}>
            Cancelar
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Salvando...' : user ? 'Salvar alterações' : 'Criar usuário'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function ResetPasswordModal({
  result,
  user,
  onClose,
}: {
  result: PasswordResetResult
  user: UserRecord
  onClose: () => void
}) {
  const [copied, setCopied] = useState(false)

  async function copyPassword() {
    try {
      await navigator.clipboard.writeText(result.temporary_password)
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title="Senha temporária gerada"
      description={`Compartilhe com ${user.name} por um canal seguro.`}
      size="sm"
    >
      <Alert tone="warning">
        Esta senha aparece apenas uma vez e não poderá ser consultada novamente. No próximo login, o
        usuário deverá trocá-la antes de acessar o sistema.
      </Alert>
      <div className="mt-4 rounded-[var(--radius-control)] border border-line bg-elevated p-4">
        <p className="text-micro font-semibold uppercase tracking-[0.4px] text-ink-tertiary">
          Senha temporária
        </p>
        <p className="mt-2 break-all font-code text-body-strong font-semibold text-ink">
          {result.temporary_password}
        </p>
      </div>
      <div className="mt-4 flex flex-wrap justify-end gap-2">
        <Button variant="secondary" onClick={() => void copyPassword()}>
          {copied ? (
            <Check aria-hidden="true" className="size-4 text-success" />
          ) : (
            <Copy aria-hidden="true" className="size-4" />
          )}
          {copied ? 'Copiado' : 'Copiar senha'}
        </Button>
        <Button onClick={onClose}>Concluir</Button>
      </div>
    </Modal>
  )
}

export function Users() {
  const [includeInactive, setIncludeInactive] = useState(false)
  const [page, setPage] = useState(1)
  const [formModal, setFormModal] = useState<{ user: UserRecord | null } | null>(null)
  const [resetTarget, setResetTarget] = useState<UserRecord | null>(null)
  const [resetResult, setResetResult] = useState<{ user: UserRecord; result: PasswordResetResult } | null>(null)
  const [isResetting, setIsResetting] = useState(false)
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; message: string } | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)

  const usersState = useAsyncData(async () => {
    const result = await listUsers({
      include_inactive: includeInactive,
      limit: PAGE_SIZE,
      offset: (page - 1) * PAGE_SIZE,
    })
    cacheProfessionals(result.items)
    return result
  }, `${includeInactive}-${page}`)

  async function toggleUser(user: UserRecord) {
    setBusyId(user.id)
    setFeedback(null)
    try {
      if (user.is_active) {
        await deactivateUser(user.id)
        setFeedback({ tone: 'success', message: `${user.name} foi desativado.` })
      } else {
        await reactivateUser(user.id)
        setFeedback({ tone: 'success', message: `${user.name} foi reativado.` })
      }
      usersState.reload()
    } catch (error: unknown) {
      setFeedback({ tone: 'error', message: parseApiError(error).message })
    } finally {
      setBusyId(null)
    }
  }

  async function confirmResetPassword() {
    if (!resetTarget) return
    const target = resetTarget
    setIsResetting(true)
    setFeedback(null)
    try {
      const result = await resetUserPassword(target.id)
      setResetResult({ user: target, result })
      setResetTarget(null)
      usersState.reload()
    } catch (error: unknown) {
      setResetTarget(null)
      setFeedback({ tone: 'error', message: parseApiError(error).message })
    } finally {
      setIsResetting(false)
    }
  }

  const users = usersState.data?.items ?? []

  return (
    <div>
      <PageHeader
        title="Usuários"
        description="Gerencie os acessos do petshop: crie contas, defina papéis, desative usuários e gere senhas temporárias."
        actions={
          <Button onClick={() => setFormModal({ user: null })}>
            <UserPlus aria-hidden="true" className="size-4" />
            Novo usuário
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
          Incluir usuários inativos
        </label>
      </div>

      {usersState.error ? (
        <Alert tone="error" className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{usersState.error}</span>
            <Button variant="secondary" onClick={usersState.reload}>
              Tentar novamente
            </Button>
          </div>
        </Alert>
      ) : null}

      {usersState.isLoading && !usersState.data ? (
        <LoadingState label="Carregando usuários..." />
      ) : users.length === 0 ? (
        <EmptyState
          icon={<UsersRound aria-hidden="true" className="size-5" />}
          title="Nenhum usuário encontrado"
          description="Crie os acessos da equipe do petshop com os papéis adequados."
          action={
            <Button onClick={() => setFormModal({ user: null })}>
              <UserPlus aria-hidden="true" className="size-4" />
              Novo usuário
            </Button>
          }
        />
      ) : (
        <section className="space-y-3">
          {users.map((user) => (
            <article
              key={user.id}
              className="rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-5"
            >
              <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                <div className="flex min-w-0 items-start gap-3.5">
                  <span
                    aria-hidden="true"
                    className="inline-flex size-11 shrink-0 items-center justify-center rounded-full bg-accent/12 text-caption font-bold text-accent"
                  >
                    {user.name
                      .split(/\s+/)
                      .filter(Boolean)
                      .slice(0, 2)
                      .map((part) => part[0]?.toUpperCase())
                      .join('')}
                  </span>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-body-strong font-semibold text-ink">{user.name}</h2>
                      <Badge tone={user.role === 'admin' ? 'accent' : 'neutral'}>
                        {ROLE_LABELS[user.role]}
                      </Badge>
                      <Badge tone={user.is_active ? 'success' : 'neutral'}>
                        {user.is_active ? 'Ativo' : 'Inativo'}
                      </Badge>
                      {user.must_change_password ? (
                        <Badge tone="warning">Senha temporária</Badge>
                      ) : null}
                    </div>
                    <p className="mt-1 break-all text-caption text-ink-secondary">{user.email}</p>
                  </div>
                </div>

                <div className="flex flex-wrap gap-2 lg:justify-end">
                  <Button variant="secondary" onClick={() => setFormModal({ user })} disabled={busyId === user.id}>
                    Editar
                  </Button>
                  <Button
                    variant="secondary"
                    onClick={() => setResetTarget(user)}
                    disabled={busyId === user.id}
                  >
                    <KeyRound aria-hidden="true" className="size-4" />
                    Redefinir senha
                  </Button>
                  <Button
                    variant={user.is_active ? 'danger' : 'secondary'}
                    onClick={() => void toggleUser(user)}
                    disabled={busyId === user.id}
                  >
                    {busyId === user.id ? (
                      <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
                    ) : (
                      <ShieldCheck aria-hidden="true" className="size-4" />
                    )}
                    {user.is_active ? 'Desativar' : 'Reativar'}
                  </Button>
                </div>
              </div>
            </article>
          ))}

          {usersState.data ? (
            <Pagination
              page={page}
              pageSize={PAGE_SIZE}
              total={usersState.data.total}
              onPageChange={setPage}
            />
          ) : null}
        </section>
      )}

      {formModal ? (
        <UserFormModal
          user={formModal.user}
          onClose={() => setFormModal(null)}
          onSaved={() => {
            setFeedback({
              tone: 'success',
              message: formModal.user ? 'Usuário atualizado com sucesso.' : 'Usuário criado com sucesso.',
            })
            usersState.reload()
          }}
        />
      ) : null}

      <ConfirmDialog
        open={Boolean(resetTarget)}
        title="Redefinir senha do usuário?"
        description={
          resetTarget
            ? `Uma senha temporária será gerada para ${resetTarget.name}. A senha atual deixará de funcionar e será obrigatório trocá-la no próximo login.`
            : ''
        }
        confirmLabel="Gerar senha temporária"
        cancelLabel="Cancelar"
        tone="danger"
        isLoading={isResetting}
        onClose={() => setResetTarget(null)}
        onConfirm={() => void confirmResetPassword()}
      />

      {resetResult ? (
        <ResetPasswordModal
          result={resetResult.result}
          user={resetResult.user}
          onClose={() => setResetResult(null)}
        />
      ) : null}
    </div>
  )
}
