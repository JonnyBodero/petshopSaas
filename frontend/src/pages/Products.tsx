import { useState, type FormEvent } from 'react'
import { Boxes, LoaderCircle, Package, Plus } from 'lucide-react'
import { getFieldError, parseApiError } from '../api/errors'
import {
  MOVEMENT_TYPE_LABELS,
  createProduct,
  createStockMovement,
  deactivateProduct,
  listProducts,
  listStockMovements,
  reactivateProduct,
  updateProduct,
  type Product,
  type ProductPayload,
  type ProductUpdatePayload,
} from '../api/products'
import { AUXILIARY_APIS } from '../api/references'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { SelectInput, TextInput } from '../components/ui/Form'
import { LoadingState } from '../components/ui/LoadingState'
import { Modal } from '../components/ui/Modal'
import { PageHeader } from '../components/ui/PageHeader'
import { Pagination } from '../components/ui/Pagination'
import { QuickCreateModal } from '../components/ui/QuickCreateModal'
import { QuickSelect } from '../components/ui/QuickSelect'
import { useAsyncData } from '../hooks/useAsyncData'
import { useAuth } from '../hooks/useAuth'
import { useReferenceCatalog } from '../hooks/useReferenceCatalog'
import {
  formatCurrency,
  formatDateTime,
  formatDecimalInput,
  normalizeMoneyInput,
} from '../lib/format'

const PAGE_SIZE = 20

function ProductFormModal({
  product,
  onClose,
  onSaved,
}: {
  product: Product | null
  onClose: () => void
  onSaved: () => void
}) {
  const [nameId, setNameId] = useState(product?.name_id ?? '')
  const [sku, setSku] = useState(product?.sku ?? '')
  const [categoryId, setCategoryId] = useState(product?.category_id ?? '')
  const [unitId, setUnitId] = useState(product?.unit_id ?? '')
  const [price, setPrice] = useState(formatDecimalInput(product?.price))
  const [packQuantity, setPackQuantity] = useState(String(product?.pack_quantity ?? 1))
  const [stockQuantity, setStockQuantity] = useState('0')
  const [minimumStock, setMinimumStock] = useState(product ? String(product.minimum_stock) : '0')
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [quickCreate, setQuickCreate] = useState<'name' | 'category' | 'unit' | null>(null)

  const namesCatalog = useReferenceCatalog(AUXILIARY_APIS.productNames)
  const categoriesCatalog = useReferenceCatalog(AUXILIARY_APIS.productCategories)
  const unitsCatalog = useReferenceCatalog(AUXILIARY_APIS.productUnits)

  const names = namesCatalog.items
  const categories = categoriesCatalog.items
  const units = unitsCatalog.items
  const resolvedUnitId =
    unitId || units.find((unit) => unit.name.toLowerCase() === 'un')?.id || ''

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const errors: Record<string, string> = {}
    if (!nameId) errors.name_id = 'Selecione ou cadastre o nome do produto.'
    if (!categoryId) errors.category_id = 'Selecione ou cadastre uma categoria.'
    if (!resolvedUnitId) errors.unit_id = 'Selecione ou cadastre uma unidade.'
    const normalizedPrice = normalizeMoneyInput(price)
    if (!normalizedPrice) errors.price = 'Informe um preço válido (ex.: 89,90).'
    const pack = Number(packQuantity)
    if (!Number.isInteger(pack) || pack <= 0) {
      errors.pack_quantity = 'Informe uma quantidade inteira maior que zero.'
    }
    const minStock = Number(minimumStock)
    if (!Number.isInteger(minStock) || minStock < 0) {
      errors.minimum_stock = 'Informe um estoque mínimo inteiro maior ou igual a zero.'
    }
    let stock = 0
    if (!product) {
      stock = Number(stockQuantity)
      if (!Number.isInteger(stock) || stock < 0) {
        errors.stock_quantity = 'Informe um estoque inicial inteiro maior ou igual a zero.'
      }
    }
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0 || !normalizedPrice) return

    setIsSubmitting(true)
    try {
      if (product) {
        const payload: ProductUpdatePayload = {
          name_id: nameId,
          sku: sku.trim() || null,
          category_id: categoryId,
          price: normalizedPrice,
          minimum_stock: minStock,
          unit_id: resolvedUnitId,
          pack_quantity: pack,
        }
        await updateProduct(product.id, payload)
      } else {
        const payload: ProductPayload = {
          name_id: nameId,
          sku: sku.trim() || null,
          category_id: categoryId,
          price: normalizedPrice,
          stock_quantity: stock,
          minimum_stock: minStock,
          unit_id: resolvedUnitId,
          pack_quantity: pack,
        }
        await createProduct(payload)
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
        title={product ? 'Editar produto' : 'Novo produto'}
        description="Preço, categoria, unidade e estoque mínimo ajudam no PDV e nos alertas de reposição."
        size="lg"
      >
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <QuickSelect
              label="Nome"
              value={nameId}
              onChange={(value) => {
                setNameId(value)
                setFieldErrors((current) => ({ ...current, name_id: '', name: '' }))
              }}
              options={names}
              placeholder={namesCatalog.isLoading ? 'Carregando nomes...' : 'Selecione o nome do produto'}
              error={fieldErrors.name_id || fieldErrors.name || undefined}
              disabled={isSubmitting}
              onQuickAdd={() => setQuickCreate('name')}
              quickAddLabel="Cadastrar novo nome de produto"
              required
            />
            <TextInput
              label="SKU"
              value={sku}
              onChange={(event) => setSku(event.target.value)}
              error={fieldErrors.sku || undefined}
              placeholder="Ex.: RAC-10"
              hint="Opcional"
              disabled={isSubmitting}
            />
            <QuickSelect
              label="Categoria"
              value={categoryId}
              onChange={(value) => {
                setCategoryId(value)
                setFieldErrors((current) => ({ ...current, category_id: '', category: '' }))
              }}
              options={categories}
              placeholder={categoriesCatalog.isLoading ? 'Carregando categorias...' : 'Selecione a categoria'}
              error={fieldErrors.category_id || fieldErrors.category || undefined}
              disabled={isSubmitting}
              onQuickAdd={() => setQuickCreate('category')}
              quickAddLabel="Cadastrar nova categoria"
              required
            />
            <QuickSelect
              label="Unidade"
              value={resolvedUnitId}
              onChange={(value) => {
                setUnitId(value)
                setFieldErrors((current) => ({ ...current, unit_id: '' }))
              }}
              options={units}
              placeholder={unitsCatalog.isLoading ? 'Carregando unidades...' : 'Selecione a unidade'}
              error={fieldErrors.unit_id || undefined}
              disabled={isSubmitting}
              onQuickAdd={() => setQuickCreate('unit')}
              quickAddLabel="Cadastrar nova unidade"
              required
            />
            <TextInput
              label="Preço (R$)"
              inputMode="decimal"
              value={price}
              onChange={(event) => setPrice(event.target.value)}
              error={fieldErrors.price || undefined}
              placeholder="189,90"
              required
              disabled={isSubmitting}
            />
            <TextInput
              label="Qtd. por embalagem"
              type="number"
              min={1}
              step={1}
              value={packQuantity}
              onChange={(event) => setPackQuantity(event.target.value)}
              error={fieldErrors.pack_quantity || undefined}
              hint="Ex.: 12 para caixa com 12 unidades"
              required
              disabled={isSubmitting}
            />
            <TextInput
              label="Estoque mínimo"
              type="number"
              min={0}
              step={1}
              value={minimumStock}
              onChange={(event) => setMinimumStock(event.target.value)}
              error={fieldErrors.minimum_stock || undefined}
              required
              disabled={isSubmitting}
            />
            {!product ? (
              <TextInput
                label="Estoque inicial"
                type="number"
                min={0}
                step={1}
                value={stockQuantity}
                onChange={(event) => setStockQuantity(event.target.value)}
                error={fieldErrors.stock_quantity || undefined}
                hint="Definido apenas na criação"
                disabled={isSubmitting}
              />
            ) : (
              <p className="self-center text-micro text-ink-tertiary">
                O saldo em estoque é alterado somente por movimentações ou vendas.
              </p>
            )}
          </div>
          {namesCatalog.error ? (
            <Alert tone="error">Não foi possível carregar os nomes: {namesCatalog.error}</Alert>
          ) : null}
          {categoriesCatalog.error ? (
            <Alert tone="error">
              Não foi possível carregar as categorias: {categoriesCatalog.error}
            </Alert>
          ) : null}
          {unitsCatalog.error ? (
            <Alert tone="error">Não foi possível carregar as unidades: {unitsCatalog.error}</Alert>
          ) : null}
          {formError ? <Alert tone="error">{formError}</Alert> : null}
          <div className="flex flex-wrap justify-end gap-2 pt-1">
            <Button variant="secondary" onClick={onClose} disabled={isSubmitting}>
              Cancelar
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Salvando...' : product ? 'Salvar alterações' : 'Cadastrar produto'}
            </Button>
          </div>
        </form>
      </Modal>

      <QuickCreateModal
        open={quickCreate === 'name'}
        title="Novo nome de produto"
        label="Nome do produto"
        placeholder="Ex.: Ração Premium 10kg"
        onClose={() => setQuickCreate(null)}
        onCreate={(name) => namesCatalog.create(name)}
        onCreated={(item) => {
          setNameId(item.id)
          setFieldErrors((errors) => ({ ...errors, name_id: '', name: '' }))
        }}
      />
      <QuickCreateModal
        open={quickCreate === 'category'}
        title="Nova categoria"
        label="Nome da categoria"
        placeholder="Ex.: Rações"
        onClose={() => setQuickCreate(null)}
        onCreate={(name) => categoriesCatalog.create(name)}
        onCreated={(item) => {
          setCategoryId(item.id)
          setFieldErrors((errors) => ({ ...errors, category_id: '', category: '' }))
        }}
      />
      <QuickCreateModal
        open={quickCreate === 'unit'}
        title="Nova unidade"
        label="Nome da unidade"
        placeholder="Ex.: kg"
        onClose={() => setQuickCreate(null)}
        onCreate={(name) => unitsCatalog.create(name)}
        onCreated={(item) => {
          setUnitId(item.id)
          setFieldErrors((errors) => ({ ...errors, unit_id: '' }))
        }}
      />
    </>
  )
}

function StockModal({
  product,
  onClose,
  onChanged,
}: {
  product: Product
  onClose: () => void
  onChanged: () => void
}) {
  const [movementType, setMovementType] = useState<'entry' | 'adjustment'>('entry')
  const [quantityDelta, setQuantityDelta] = useState('')
  const [reason, setReason] = useState('')
  const [currentStock, setCurrentStock] = useState(product.stock_quantity)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const movementsState = useAsyncData(
    () => listStockMovements(product.id, { limit: 50 }),
    product.id,
  )

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    setSuccessMessage(null)
    const errors: Record<string, string> = {}
    const delta = Number(quantityDelta)
    if (!Number.isInteger(delta)) {
      errors.quantity_delta = 'Informe uma quantidade inteira.'
    } else if (movementType === 'entry' && delta <= 0) {
      errors.quantity_delta = 'A entrada exige quantidade maior que zero.'
    } else if (movementType === 'adjustment' && delta === 0) {
      errors.quantity_delta = 'O ajuste exige quantidade diferente de zero.'
    }
    if (!reason.trim()) errors.reason = 'Informe o motivo da movimentação.'
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return

    setIsSubmitting(true)
    try {
      const movement = await createStockMovement(product.id, {
        movement_type: movementType,
        quantity_delta: delta,
        reason: reason.trim(),
      })
      setCurrentStock(movement.balance_after)
      setQuantityDelta('')
      setReason('')
      setSuccessMessage('Movimentação registrada com sucesso.')
      movementsState.reload()
      onChanged()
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
      title={`Estoque · ${product.name}`}
      description={`Saldo atual: ${currentStock} unidade(s) · mínimo ${product.minimum_stock}`}
      size="lg"
    >
      <form onSubmit={handleSubmit} noValidate className="rounded-[var(--radius-control)] border border-line bg-elevated p-4">
        <h3 className="text-body-strong font-semibold text-ink">Nova movimentação</h3>
        <div className="mt-3 grid gap-4 sm:grid-cols-2">
          <SelectInput
            label="Tipo"
            value={movementType}
            onChange={(event) => setMovementType(event.target.value as 'entry' | 'adjustment')}
            disabled={isSubmitting}
          >
            <option value="entry">Entrada</option>
            <option value="adjustment">Ajuste</option>
          </SelectInput>
          <TextInput
            label={movementType === 'entry' ? 'Quantidade (+)' : 'Ajuste (use negativo para baixar)'}
            type="number"
            step={1}
            value={quantityDelta}
            onChange={(event) => setQuantityDelta(event.target.value)}
            error={getFieldError(fieldErrors, 'quantity_delta') || undefined}
            placeholder={movementType === 'entry' ? 'Ex.: 10' : 'Ex.: -2 ou 3'}
            required
            disabled={isSubmitting}
          />
        </div>
        <TextInput
          label="Motivo"
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          error={fieldErrors.reason || undefined}
          placeholder="Ex.: Compra de fornecedor, ajuste de inventário..."
          required
          disabled={isSubmitting}
          containerClassName="mt-4"
        />
        {formError ? (
          <Alert tone="error" className="mt-3">
            {formError}
          </Alert>
        ) : null}
        {successMessage ? (
          <Alert tone="success" className="mt-3">
            {successMessage}
          </Alert>
        ) : null}
        <div className="mt-3 flex justify-end">
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Registrando...' : 'Registrar movimentação'}
          </Button>
        </div>
      </form>

      <div className="mt-5">
        <h3 className="text-body-strong font-semibold text-ink">Histórico de movimentações</h3>
        {movementsState.isLoading && !movementsState.data ? (
          <div className="mt-3">
            <LoadingState label="Carregando movimentações..." />
          </div>
        ) : movementsState.error ? (
          <Alert tone="error" className="mt-3">
            {movementsState.error}
          </Alert>
        ) : (movementsState.data?.items.length ?? 0) === 0 ? (
          <p className="mt-2 text-caption text-ink-secondary">Nenhuma movimentação registrada.</p>
        ) : (
          <ul className="mt-2 divide-y divide-line">
            {movementsState.data?.items.map((movement) => (
              <li key={movement.id} className="flex flex-wrap items-start justify-between gap-2 py-2.5">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={movement.quantity_delta > 0 ? 'success' : 'danger'}>
                      {MOVEMENT_TYPE_LABELS[movement.movement_type]} ·{' '}
                      {movement.quantity_delta > 0 ? '+' : ''}
                      {movement.quantity_delta}
                    </Badge>
                    <span className="text-caption font-semibold text-ink">
                      Saldo: {movement.balance_after}
                    </span>
                  </div>
                  <p className="mt-1 text-micro text-ink-secondary">{movement.reason ?? 'Sem motivo informado'}</p>
                </div>
                <span className="text-micro text-ink-tertiary">{formatDateTime(movement.created_at)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Modal>
  )
}

export function Products() {
  const { user } = useAuth()
  const canManage = user?.role === 'admin'
  const [includeInactive, setIncludeInactive] = useState(false)
  const [page, setPage] = useState(1)
  const [formModal, setFormModal] = useState<{ product: Product | null } | null>(null)
  const [stockProduct, setStockProduct] = useState<Product | null>(null)
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; message: string } | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)

  const productsState = useAsyncData(
    () =>
      listProducts({
        include_inactive: canManage && includeInactive,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      }),
    `${canManage ? includeInactive : false}-${page}`,
  )

  async function toggleProduct(product: Product) {
    if (!canManage) return
    setBusyId(product.id)
    setFeedback(null)
    try {
      if (product.is_active) {
        await deactivateProduct(product.id)
        setFeedback({ tone: 'success', message: `${product.name} foi desativado.` })
      } else {
        await reactivateProduct(product.id)
        setFeedback({ tone: 'success', message: `${product.name} foi reativado.` })
      }
      productsState.reload()
    } catch (error: unknown) {
      setFeedback({ tone: 'error', message: parseApiError(error).message })
    } finally {
      setBusyId(null)
    }
  }

  const products = productsState.data?.items ?? []

  return (
    <div>
      <PageHeader
        title="Produtos e estoque"
        description={
          canManage
            ? 'Cadastre produtos, acompanhe o estoque mínimo e registre entradas e ajustes.'
            : 'Consulte os produtos ativos e o saldo disponível para venda no PDV.'
        }
        actions={
          canManage ? (
            <Button onClick={() => setFormModal({ product: null })}>
              <Plus aria-hidden="true" className="size-4" />
              Novo produto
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
            Incluir produtos inativos
          </label>
        </div>
      ) : null}

      {productsState.error ? (
        <Alert tone="error" className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{productsState.error}</span>
            <Button variant="secondary" onClick={productsState.reload}>
              Tentar novamente
            </Button>
          </div>
        </Alert>
      ) : null}

      {productsState.isLoading && !productsState.data ? (
        <LoadingState label="Carregando produtos..." />
      ) : products.length === 0 ? (
        <EmptyState
          icon={<Package aria-hidden="true" className="size-5" />}
          title="Nenhum produto cadastrado"
          description={
            canManage
              ? 'Cadastre produtos para controlar o estoque e vender no PDV.'
              : 'Peça ao administrador para cadastrar os produtos do petshop.'
          }
          action={
            canManage ? (
              <Button onClick={() => setFormModal({ product: null })}>
                <Plus aria-hidden="true" className="size-4" />
                Novo produto
              </Button>
            ) : undefined
          }
        />
      ) : (
        <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {products.map((product) => (
            <article
              key={product.id}
              className="flex flex-col rounded-[var(--radius-feature)] border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-5"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="text-body-strong font-semibold text-ink">{product.name}</h2>
                  <p className="mt-1 text-micro text-ink-tertiary">
                    {product.category} · Embalagem {product.pack_quantity} {product.unit}
                    {product.sku ? ` · SKU ${product.sku}` : ''}
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1.5">
                  <Badge tone={product.is_active ? 'success' : 'neutral'}>
                    {product.is_active ? 'Ativo' : 'Inativo'}
                  </Badge>
                  {product.low_stock && product.is_active ? (
                    <Badge tone="warning">Estoque baixo</Badge>
                  ) : null}
                </div>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-3 rounded-[var(--radius-control)] bg-elevated p-3">
                <div>
                  <p className="text-nano uppercase tracking-[0.3px] text-ink-tertiary">Preço</p>
                  <p className="mt-0.5 text-caption font-semibold text-ink">
                    {formatCurrency(product.price)}
                  </p>
                </div>
                <div>
                  <p className="text-nano uppercase tracking-[0.3px] text-ink-tertiary">Estoque</p>
                  <p className="mt-0.5 text-caption font-semibold text-ink">
                    {product.stock_quantity} {product.unit}
                    <span className="ml-1 font-normal text-ink-tertiary">
                      (mín. {product.minimum_stock})
                    </span>
                  </p>
                </div>
              </div>

              {canManage ? (
                <div className="mt-4 flex flex-wrap gap-2">
                  <Button variant="secondary" onClick={() => setFormModal({ product })} disabled={busyId === product.id}>
                    Editar
                  </Button>
                  <Button variant="secondary" onClick={() => setStockProduct(product)} disabled={busyId === product.id}>
                    <Boxes aria-hidden="true" className="size-4" />
                    Estoque
                  </Button>
                  <Button
                    variant={product.is_active ? 'danger' : 'secondary'}
                    onClick={() => void toggleProduct(product)}
                    disabled={busyId === product.id}
                  >
                    {busyId === product.id ? (
                      <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
                    ) : null}
                    {product.is_active ? 'Desativar' : 'Reativar'}
                  </Button>
                </div>
              ) : null}
            </article>
          ))}
        </section>
      )}

      {productsState.data ? (
        <Pagination
          page={page}
          pageSize={PAGE_SIZE}
          total={productsState.data.total}
          onPageChange={setPage}
        />
      ) : null}

      {formModal ? (
        <ProductFormModal
          product={formModal.product}
          onClose={() => setFormModal(null)}
          onSaved={() => {
            setFeedback({
              tone: 'success',
              message: formModal.product ? 'Produto atualizado com sucesso.' : 'Produto cadastrado com sucesso.',
            })
            productsState.reload()
          }}
        />
      ) : null}

      {stockProduct ? (
        <StockModal
          product={stockProduct}
          onClose={() => setStockProduct(null)}
          onChanged={() => {
            setFeedback({ tone: 'success', message: 'Estoque atualizado.' })
            productsState.reload()
          }}
        />
      ) : null}
    </div>
  )
}
