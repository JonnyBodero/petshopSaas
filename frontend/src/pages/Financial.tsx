import { useState, type FormEvent, type ReactNode } from 'react'
import { ChartColumn, Plus, TrendingDown, TrendingUp, Wallet } from 'lucide-react'
import { getFieldError, parseApiError } from '../api/errors'
import {
  ENTRY_TYPE_LABELS,
  createExpense,
  getFinancialSummary,
  listFinancialEntries,
  type FinancialEntry,
  type FinancialEntryType,
  type FinancialSummary,
} from '../api/financial'
import { AUXILIARY_APIS } from '../api/references'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { SelectInput, TextInput, controlClass } from '../components/ui/Form'
import { LoadingState } from '../components/ui/LoadingState'
import { Modal } from '../components/ui/Modal'
import { PageHeader } from '../components/ui/PageHeader'
import { Pagination } from '../components/ui/Pagination'
import { QuickCreateModal } from '../components/ui/QuickCreateModal'
import { QuickSelect } from '../components/ui/QuickSelect'
import { useAsyncData } from '../hooks/useAsyncData'
import { useReferenceCatalog } from '../hooks/useReferenceCatalog'
import {
  ENTRY_TYPE_TONES,
  formatCurrency,
  formatDate,
  formatDateTime,
  monthRange,
  normalizeMoneyInput,
  toLocalDateString,
} from '../lib/format'

const PAGE_SIZE = 20

function ExpenseFormModal({
  onClose,
  onSaved,
}: {
  onClose: () => void
  onSaved: () => void
}) {
  const [descriptionId, setDescriptionId] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [amount, setAmount] = useState('')
  const [date, setDate] = useState(toLocalDateString())
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [quickCreate, setQuickCreate] = useState<'description' | 'category' | null>(null)

  const descriptionsCatalog = useReferenceCatalog(AUXILIARY_APIS.expenseDescriptions)
  const categoriesCatalog = useReferenceCatalog(AUXILIARY_APIS.expenseCategories)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const errors: Record<string, string> = {}
    if (!descriptionId) errors.description_id = 'Selecione ou cadastre uma descrição.'
    if (!categoryId) errors.category_id = 'Selecione ou cadastre uma categoria.'
    const normalizedAmount = normalizeMoneyInput(amount)
    if (!normalizedAmount || normalizedAmount === '0.00') {
      errors.amount = 'Informe um valor maior que zero (ex.: 240,00).'
    }
    if (!date) errors.date = 'Informe a data da despesa.'
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0 || !normalizedAmount) return

    setIsSubmitting(true)
    try {
      await createExpense({
        description_id: descriptionId,
        category_id: categoryId,
        amount: normalizedAmount,
        date,
      })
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
        title="Nova despesa"
        description="Despesas são imutáveis no MVP e entram no resumo financeiro pela data informada."
      >
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <QuickSelect
            label="Descrição"
            value={descriptionId}
            onChange={(value) => {
              setDescriptionId(value)
              setFieldErrors((current) => ({
                ...current,
                description_id: '',
                description: '',
              }))
            }}
            options={descriptionsCatalog.items}
            placeholder={
              descriptionsCatalog.isLoading
                ? 'Carregando descrições...'
                : 'Selecione a descrição'
            }
            error={fieldErrors.description_id || fieldErrors.description || undefined}
            disabled={isSubmitting}
            onQuickAdd={() => setQuickCreate('description')}
            quickAddLabel="Cadastrar nova descrição de despesa"
            required
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <QuickSelect
              label="Categoria"
              value={categoryId}
              onChange={(value) => {
                setCategoryId(value)
                setFieldErrors((current) => ({
                  ...current,
                  category_id: '',
                  category: '',
                }))
              }}
              options={categoriesCatalog.items}
              placeholder={
                categoriesCatalog.isLoading
                  ? 'Carregando categorias...'
                  : 'Selecione a categoria'
              }
              error={fieldErrors.category_id || fieldErrors.category || undefined}
              disabled={isSubmitting}
              onQuickAdd={() => setQuickCreate('category')}
              quickAddLabel="Cadastrar nova categoria de despesa"
              required
            />
            <TextInput
              label="Valor (R$)"
              inputMode="decimal"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              error={getFieldError(fieldErrors, 'amount') || undefined}
              placeholder="240,00"
              required
              disabled={isSubmitting}
            />
            <TextInput
              label="Data"
              type="date"
              value={date}
              onChange={(event) => setDate(event.target.value)}
              error={fieldErrors.date || undefined}
              required
              disabled={isSubmitting}
              containerClassName="sm:col-span-2"
            />
          </div>
          {descriptionsCatalog.error ? (
            <Alert tone="error">
              Não foi possível carregar as descrições: {descriptionsCatalog.error}
            </Alert>
          ) : null}
          {categoriesCatalog.error ? (
            <Alert tone="error">
              Não foi possível carregar as categorias: {categoriesCatalog.error}
            </Alert>
          ) : null}
          {formError ? <Alert tone="error">{formError}</Alert> : null}
          <div className="flex flex-wrap justify-end gap-2 pt-1">
            <Button variant="secondary" onClick={onClose} disabled={isSubmitting}>
              Cancelar
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Lançando...' : 'Lançar despesa'}
            </Button>
          </div>
        </form>
      </Modal>

      <QuickCreateModal
        open={quickCreate === 'description'}
        title="Nova descrição de despesa"
        label="Nome da descrição"
        placeholder="Ex.: Energia elétrica"
        onClose={() => setQuickCreate(null)}
        onCreate={(name) => descriptionsCatalog.create(name)}
        onCreated={(item) => {
          setDescriptionId(item.id)
          setFieldErrors((errors) => ({ ...errors, description_id: '', description: '' }))
        }}
      />
      <QuickCreateModal
        open={quickCreate === 'category'}
        title="Nova categoria de despesa"
        label="Nome da categoria"
        placeholder="Ex.: Utilidades"
        onClose={() => setQuickCreate(null)}
        onCreate={(name) => categoriesCatalog.create(name)}
        onCreated={(item) => {
          setCategoryId(item.id)
          setFieldErrors((errors) => ({ ...errors, category_id: '', category: '' }))
        }}
      />
    </>
  )
}

function SummaryCard({
  label,
  value,
  icon,
  tone = 'neutral',
}: {
  label: string
  value: string
  icon: ReactNode
  tone?: 'neutral' | 'positive' | 'negative'
}) {
  const valueColor =
    tone === 'positive' ? 'text-success' : tone === 'negative' ? 'text-danger' : 'text-ink'
  return (
    <div className="rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-5">
      <div className="flex items-center justify-between gap-3">
        <p className="text-micro font-semibold uppercase tracking-[0.4px] text-ink-tertiary">
          {label}
        </p>
        <span className="text-accent">{icon}</span>
      </div>
      <p className={`mt-2 font-heading text-[1.75rem] font-semibold leading-none ${valueColor}`}>
        {value}
      </p>
    </div>
  )
}

export function Financial() {
  const initialRange = monthRange()
  const [draftStart, setDraftStart] = useState(initialRange.start)
  const [draftEnd, setDraftEnd] = useState(initialRange.end)
  const [period, setPeriod] = useState(initialRange)
  const [filterError, setFilterError] = useState<string | null>(null)
  const [entryType, setEntryType] = useState<'' | FinancialEntryType>('')
  const [page, setPage] = useState(1)
  const [refreshVersion, setRefreshVersion] = useState(0)
  const [expenseOpen, setExpenseOpen] = useState(false)
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; message: string } | null>(null)

  const summaryState = useAsyncData<FinancialSummary>(
    () => getFinancialSummary(period.start, period.end),
    `${period.start}-${period.end}-${refreshVersion}`,
  )

  const entriesState = useAsyncData(
    () =>
      listFinancialEntries({
        start_date: period.start,
        end_date: period.end,
        entry_type: entryType || undefined,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      }),
    `${period.start}-${period.end}-${entryType}-${page}-${refreshVersion}`,
  )

  function applyPeriod(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFilterError(null)
    if (!draftStart || !draftEnd) {
      setFilterError('Informe a data inicial e a data final.')
      return
    }
    if (draftStart > draftEnd) {
      setFilterError('A data inicial não pode ser posterior à data final.')
      return
    }
    setPeriod({ start: draftStart, end: draftEnd })
    setPage(1)
    setRefreshVersion((current) => current + 1)
  }

  const entries = entriesState.data?.items ?? []

  return (
    <div>
      <PageHeader
        title="Financeiro"
        description="Acompanhe receitas das vendas, estornos e despesas por período. O saldo é calculado automaticamente."
        actions={
          <Button onClick={() => setExpenseOpen(true)}>
            <Plus aria-hidden="true" className="size-4" />
            Nova despesa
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
        <form onSubmit={applyPeriod} noValidate className="grid gap-4 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_auto] lg:items-end">
          <div>
            <label htmlFor="financial-start" className="mb-1.5 block text-caption font-semibold text-ink">
              Data inicial
            </label>
            <input
              id="financial-start"
              type="date"
              value={draftStart}
              onChange={(event) => setDraftStart(event.target.value)}
              className={controlClass(Boolean(filterError))}
            />
          </div>
          <div>
            <label htmlFor="financial-end" className="mb-1.5 block text-caption font-semibold text-ink">
              Data final
            </label>
            <input
              id="financial-end"
              type="date"
              value={draftEnd}
              onChange={(event) => setDraftEnd(event.target.value)}
              className={controlClass(Boolean(filterError))}
            />
          </div>
          <Button type="submit" variant="secondary">
            Aplicar período
          </Button>
        </form>
        {filterError ? (
          <Alert tone="error" className="mt-3">
            {filterError}
          </Alert>
        ) : null}
        <p className="mt-3 text-micro text-ink-tertiary">
          Período aplicado: {formatDate(period.start)} a {formatDate(period.end)}
        </p>
      </section>

      {summaryState.error ? (
        <Alert tone="error" className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{summaryState.error}</span>
            <Button variant="secondary" onClick={summaryState.reload}>
              Tentar novamente
            </Button>
          </div>
        </Alert>
      ) : summaryState.isLoading && !summaryState.data ? (
        <LoadingState label="Carregando resumo financeiro..." />
      ) : summaryState.data ? (
        <section aria-label="Resumo do período" className="mb-6 grid gap-4 sm:grid-cols-3">
          <SummaryCard
            label="Receita líquida"
            value={formatCurrency(summaryState.data.total_revenue)}
            icon={<TrendingUp aria-hidden="true" className="size-4" />}
            tone="positive"
          />
          <SummaryCard
            label="Despesas"
            value={formatCurrency(summaryState.data.total_expense)}
            icon={<TrendingDown aria-hidden="true" className="size-4" />}
            tone="negative"
          />
          <SummaryCard
            label="Saldo"
            value={formatCurrency(summaryState.data.balance)}
            icon={Number(summaryState.data.balance) >= 0 ? <Wallet aria-hidden="true" className="size-4" /> : <ChartColumn aria-hidden="true" className="size-4" />}
            tone={Number(summaryState.data.balance) >= 0 ? 'neutral' : 'negative'}
          />
        </section>
      ) : null}

      <section className="rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-6">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="font-heading text-[1.375rem] font-semibold text-ink">
              Lançamentos do período
            </h2>
            <p className="mt-0.5 text-micro text-ink-tertiary">
              Receitas de vendas, estornos de cancelamentos e despesas manuais.
            </p>
          </div>
          <div className="w-full sm:w-56">
            <SelectInput
              label="Tipo de lançamento"
              value={entryType}
              onChange={(event) => {
                setEntryType(event.target.value as '' | FinancialEntryType)
                setPage(1)
              }}
            >
              <option value="">Todos os tipos</option>
              {(Object.keys(ENTRY_TYPE_LABELS) as FinancialEntryType[]).map((type) => (
                <option key={type} value={type}>
                  {ENTRY_TYPE_LABELS[type]}
                </option>
              ))}
            </SelectInput>
          </div>
        </div>

        {entriesState.error ? (
          <Alert tone="error" className="mb-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span>{entriesState.error}</span>
              <Button variant="secondary" onClick={entriesState.reload}>
                Tentar novamente
              </Button>
            </div>
          </Alert>
        ) : null}

        {entriesState.isLoading && !entriesState.data ? (
          <LoadingState label="Carregando lançamentos..." />
        ) : entries.length === 0 ? (
          <EmptyState
            icon={<ChartColumn aria-hidden="true" className="size-5" />}
            title="Nenhum lançamento no período"
            description="Vendas finalizadas, estornos e despesas lançadas aparecerão aqui."
          />
        ) : (
          <ul className="divide-y divide-line">
            {entries.map((entry: FinancialEntry) => (
              <li key={entry.id} className="flex flex-wrap items-start justify-between gap-3 py-3.5 first:pt-0 last:pb-0">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={ENTRY_TYPE_TONES[entry.entry_type]}>
                      {ENTRY_TYPE_LABELS[entry.entry_type]}
                    </Badge>
                    <span className="text-caption font-semibold text-ink">{entry.description}</span>
                  </div>
                  <p className="mt-1 text-micro text-ink-tertiary">
                    {entry.category ? `${entry.category} · ` : ''}
                    {formatDateTime(entry.occurred_at)}
                    {entry.source_sale_id ? (
                      <>
                        {' · '}
                        <span title={`Venda ${entry.source_sale_id}`}>
                          Venda {entry.source_sale_id.slice(0, 8)}
                        </span>
                      </>
                    ) : null}
                  </p>
                </div>
                <span
                  className={`text-caption font-semibold ${
                    entry.entry_type === 'expense' || entry.entry_type === 'reversal'
                      ? 'text-danger'
                      : 'text-success'
                  }`}
                >
                  {entry.entry_type === 'expense' || entry.entry_type === 'reversal' ? '- ' : '+ '}
                  {formatCurrency(entry.amount)}
                </span>
              </li>
            ))}
          </ul>
        )}

        {entriesState.data ? (
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={entriesState.data.total}
            onPageChange={setPage}
          />
        ) : null}
      </section>

      {expenseOpen ? (
        <ExpenseFormModal
          onClose={() => setExpenseOpen(false)}
          onSaved={() => {
            setFeedback({ tone: 'success', message: 'Despesa lançada com sucesso.' })
            setRefreshVersion((current) => current + 1)
          }}
        />
      ) : null}
    </div>
  )
}
