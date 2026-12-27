import { useMemo, useState, type FormEvent } from 'react'
import {
  LoaderCircle,
  Plus,
  ReceiptText,
  Search,
  ShoppingCart,
  Trash2,
} from 'lucide-react'
import { listAppointments, type Appointment } from '../api/appointments'
import { parseApiError } from '../api/errors'
import { listProducts } from '../api/products'
import {
  PAYMENT_METHOD_LABELS,
  SALE_STATUS_LABELS,
  cancelSale,
  createSale,
  getSale,
  type PaymentMethod,
  type Sale,
  type SaleItemPayload,
} from '../api/sales'
import { listServices, type Service } from '../api/services'
import { listTutorPets, listTutors, type Pet } from '../api/tutors'
import { Alert } from '../components/ui/Alert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { ConfirmDialog } from '../components/ui/ConfirmDialog'
import { SelectInput, TextInput, controlClass } from '../components/ui/Form'
import { PageHeader } from '../components/ui/PageHeader'
import { useAsyncData } from '../hooks/useAsyncData'
import { useAuth } from '../hooks/useAuth'
import { formatCurrency, formatDateTime, toLocalDateString } from '../lib/format'

type CartItem =
  | {
      item_type: 'product'
      product_id: string
      name: string
      quantity: number
      unit_price: string
      stock_quantity: number
    }
  | {
      item_type: 'service'
      appointment_id: string
      name: string
      pet_name: string
      tutor_name: string
      unit_price: string | null
    }

function serviceUnitPrice(service: Service | undefined, petSize: Pet['size']): string | null {
  if (!service) return null
  if (petSize === 'small') return service.price_small
  if (petSize === 'medium') return service.price_medium
  return service.price_large
}

function saleFromAppointment(
  appointment: Appointment,
  services: Service[],
): string | null {
  const service = services.find((item) => item.id === appointment.service_id)
  return serviceUnitPrice(service, appointment.pet.size)
}

function itemSubtotal(item: CartItem): number {
  const unit = Number(item.unit_price ?? '0')
  if (item.item_type === 'product') {
    return unit * item.quantity
  }
  return unit
}

export function Sales() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'

  const [tutorId, setTutorId] = useState('')
  const [petId, setPetId] = useState('')
  const [paymentMethod, setPaymentMethod] = useState<PaymentMethod>('pix')
  const [selectedProductId, setSelectedProductId] = useState('')
  const [productQuantity, setProductQuantity] = useState('1')
  const [serviceDate, setServiceDate] = useState(toLocalDateString())
  const [selectedAppointmentId, setSelectedAppointmentId] = useState('')
  const [items, setItems] = useState<CartItem[]>([])
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; message: string } | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [sale, setSale] = useState<Sale | null>(null)
  const [lookupId, setLookupId] = useState('')
  const [lookupError, setLookupError] = useState<string | null>(null)
  const [isLookingUp, setIsLookingUp] = useState(false)
  const [cancelOpen, setCancelOpen] = useState(false)
  const [isCancelling, setIsCancelling] = useState(false)

  const catalogState = useAsyncData(async () => {
    const [tutors, products, services] = await Promise.all([
      listTutors({ limit: 100 }),
      listProducts({ limit: 100 }),
      listServices({ limit: 100 }),
    ])
    return { tutors: tutors.items, products: products.items, services: services.items }
  }, 'pdv-catalog')

  const petsState = useAsyncData(async () => {
    if (!tutorId) return { items: [] as Pet[] }
    const result = await listTutorPets(tutorId, { limit: 100 })
    return { items: result.items }
  }, tutorId)

  const completedState = useAsyncData(async () => {
    if (!serviceDate) return { items: [] as Appointment[] }
    const result = await listAppointments({
      data_inicial: serviceDate,
      status: 'concluido',
      limit: 100,
    })
    return { items: result.items }
  }, serviceDate)

  const tutors = catalogState.data?.tutors ?? []
  const products = catalogState.data?.products ?? []
  const services = catalogState.data?.services ?? []
  const pets = petsState.data?.items ?? []
  const completedAppointments = completedState.data?.items ?? []

  const selectedProduct = products.find((product) => product.id === selectedProductId)
  const addedProductIds = new Set(
    items.filter((item) => item.item_type === 'product').map((item) => item.product_id),
  )
  const addedAppointmentIds = new Set(
    items.filter((item) => item.item_type === 'service').map((item) => item.appointment_id),
  )
  const availableProducts = products.filter(
    (product) => product.is_active && product.stock_quantity > 0 && !addedProductIds.has(product.id),
  )
  const availableAppointments = completedAppointments.filter(
    (appointment) => !addedAppointmentIds.has(appointment.id),
  )

  const estimatedTotal = useMemo(
    () => items.reduce((sum, item) => sum + itemSubtotal(item), 0),
    [items],
  )

  function handleAddProduct() {
    setFeedback(null)
    if (!selectedProduct) {
      setFeedback({ tone: 'error', message: 'Selecione um produto para adicionar.' })
      return
    }
    const quantity = Number(productQuantity)
    if (!Number.isInteger(quantity) || quantity <= 0) {
      setFeedback({ tone: 'error', message: 'Informe uma quantidade inteira maior que zero.' })
      return
    }
    if (quantity > selectedProduct.stock_quantity) {
      setFeedback({
        tone: 'error',
        message: `Estoque insuficiente: ${selectedProduct.name} tem ${selectedProduct.stock_quantity} ${selectedProduct.unit}.`,
      })
      return
    }
    if (addedProductIds.has(selectedProduct.id)) {
      setFeedback({ tone: 'error', message: 'Este produto já está na venda.' })
      return
    }
    setItems((current) => [
      ...current,
      {
        item_type: 'product',
        product_id: selectedProduct.id,
        name: selectedProduct.name,
        quantity,
        unit_price: selectedProduct.price,
        stock_quantity: selectedProduct.stock_quantity,
      },
    ])
    setSelectedProductId('')
    setProductQuantity('1')
  }

  function handleAddService() {
    setFeedback(null)
    if (!selectedAppointmentId) {
      setFeedback({ tone: 'error', message: 'Selecione um agendamento concluído para adicionar.' })
      return
    }
    const appointment = completedAppointments.find((item) => item.id === selectedAppointmentId)
    if (!appointment) {
      setFeedback({ tone: 'error', message: 'Agendamento não encontrado na data selecionada.' })
      return
    }
    if (addedAppointmentIds.has(appointment.id)) {
      setFeedback({ tone: 'error', message: 'Este agendamento já está na venda.' })
      return
    }
    const unitPrice = saleFromAppointment(appointment, services)
    setItems((current) => [
      ...current,
      {
        item_type: 'service',
        appointment_id: appointment.id,
        name: `${appointment.service.name} · ${appointment.pet.name}`,
        pet_name: appointment.pet.name,
        tutor_name: appointment.tutor.name,
        unit_price: unitPrice,
      },
    ])
    setSelectedAppointmentId('')
  }

  function removeItem(index: number) {
    setItems((current) => current.filter((_, itemIndex) => itemIndex !== index))
  }

  function resetSaleForm() {
    setTutorId('')
    setPetId('')
    setPaymentMethod('pix')
    setItems([])
    setSelectedProductId('')
    setProductQuantity('1')
    setSelectedAppointmentId('')
    setLookupError(null)
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFeedback(null)
    if (items.length === 0) {
      setFeedback({ tone: 'error', message: 'Adicione ao menos um item para finalizar a venda.' })
      return
    }
    if (petId && !tutorId) {
      setFeedback({ tone: 'error', message: 'Selecione o tutor antes do pet.' })
      return
    }

    const payloadItems: SaleItemPayload[] = items.map((item) =>
      item.item_type === 'product'
        ? { item_type: 'product', product_id: item.product_id, quantity: item.quantity }
        : { item_type: 'service', appointment_id: item.appointment_id },
    )

    setIsSubmitting(true)
    try {
      const created = await createSale({
        ...(tutorId ? { tutor_id: tutorId } : {}),
        ...(petId ? { pet_id: petId } : {}),
        payment_method: paymentMethod,
        items: payloadItems,
      })
      setSale(created)
      setFeedback({ tone: 'success', message: 'Venda finalizada com sucesso.' })
      resetSaleForm()
      catalogState.reload()
      completedState.reload()
    } catch (error: unknown) {
      setFeedback({ tone: 'error', message: parseApiError(error).message })
    } finally {
      setIsSubmitting(false)
    }
  }

  async function handleLookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLookupError(null)
    setFeedback(null)
    const id = lookupId.trim()
    if (!id) {
      setLookupError('Informe o ID da venda.')
      return
    }
    setIsLookingUp(true)
    try {
      const found = await getSale(id)
      setSale(found)
    } catch (error: unknown) {
      setLookupError(parseApiError(error).message)
    } finally {
      setIsLookingUp(false)
    }
  }

  async function handleCancelSale() {
    if (!sale) return
    setIsCancelling(true)
    setFeedback(null)
    try {
      const cancelled = await cancelSale(sale.id)
      setSale(cancelled)
      setCancelOpen(false)
      setFeedback({ tone: 'success', message: 'Venda cancelada, estoque devolvido e estorno registrado.' })
      catalogState.reload()
    } catch (error: unknown) {
      setCancelOpen(false)
      setFeedback({ tone: 'error', message: parseApiError(error).message })
    } finally {
      setIsCancelling(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="PDV"
        description="Registre vendas de produtos e de serviços concluídos na agenda, com baixa automática de estoque e lançamento financeiro."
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

      {sale ? (
        <section className="mb-6 rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)] sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <ReceiptText aria-hidden="true" className="size-5 text-accent" />
                <h2 className="font-heading text-[1.375rem] font-semibold text-ink">
                  Venda {sale.id.slice(0, 8)}
                </h2>
                <Badge tone={sale.status === 'finalizada' ? 'success' : 'danger'}>
                  {SALE_STATUS_LABELS[sale.status]}
                </Badge>
              </div>
              <p className="mt-1 text-micro text-ink-tertiary">
                {formatDateTime(sale.created_at)} · {PAYMENT_METHOD_LABELS[sale.payment_method]} · ID{' '}
                <span className="font-code">{sale.id}</span>
              </p>
              {sale.cancelled_at ? (
                <p className="mt-1 text-micro text-danger">
                  Cancelada em {formatDateTime(sale.cancelled_at)}
                </p>
              ) : null}
            </div>
            <div className="flex flex-wrap gap-2">
              {isAdmin && sale.status === 'finalizada' ? (
                <Button variant="danger" onClick={() => setCancelOpen(true)}>
                  Cancelar venda
                </Button>
              ) : null}
              <Button
                variant="secondary"
                onClick={() => {
                  setSale(null)
                  setFeedback(null)
                }}
              >
                Nova venda
              </Button>
            </div>
          </div>

          <ul className="mt-4 divide-y divide-line rounded-[var(--radius-control)] border border-line">
            {sale.items.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 px-3.5 py-3">
                <div className="min-w-0">
                  <p className="text-caption font-semibold text-ink">{item.description}</p>
                  <p className="text-micro text-ink-tertiary">
                    {item.item_type === 'product' ? 'Produto' : 'Serviço'} · {item.quantity} x{' '}
                    {formatCurrency(item.unit_price)}
                  </p>
                </div>
                <span className="text-caption font-semibold text-ink">
                  {formatCurrency(item.subtotal)}
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-4 flex items-center justify-between gap-4 rounded-[var(--radius-control)] bg-elevated px-4 py-3">
            <span className="text-caption font-semibold text-ink-secondary">Total</span>
            <span className="font-heading text-[1.5rem] font-semibold text-ink">
              {formatCurrency(sale.total_amount)}
            </span>
          </div>
        </section>
      ) : null}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <form
          onSubmit={handleSubmit}
          noValidate
          className="rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)] sm:p-6"
        >
          <div className="flex items-center gap-2.5">
            <span className="inline-flex size-10 items-center justify-center rounded-[var(--radius-control)] bg-accent/12 text-accent">
              <ShoppingCart aria-hidden="true" className="size-5" />
            </span>
            <div>
              <h2 className="font-heading text-[1.375rem] font-semibold text-ink">Nova venda</h2>
              <p className="text-micro text-ink-tertiary">
                O total final é calculado pelo servidor com os preços vigentes.
              </p>
            </div>
          </div>

          {catalogState.error ? (
            <Alert tone="error" className="mt-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span>{catalogState.error}</span>
                <Button variant="secondary" onClick={catalogState.reload}>
                  Tentar novamente
                </Button>
              </div>
            </Alert>
          ) : null}

          <div className="mt-5 grid gap-4 sm:grid-cols-2">
            <SelectInput
              label="Tutor (opcional)"
              hint="Vincule a venda a um cliente"
              value={tutorId}
              onChange={(event) => {
                setTutorId(event.target.value)
                setPetId('')
              }}
              disabled={catalogState.isLoading || isSubmitting}
            >
              <option value="">Sem tutor vinculado</option>
              {tutors.map((tutor) => (
                <option key={tutor.id} value={tutor.id}>
                  {tutor.name}
                </option>
              ))}
            </SelectInput>

            <SelectInput
              label="Pet (opcional)"
              value={petId}
              onChange={(event) => setPetId(event.target.value)}
              hint={petsState.isLoading ? 'Carregando...' : undefined}
              disabled={!tutorId || isSubmitting || petsState.isLoading}
            >
              <option value="">
                {!tutorId ? 'Selecione um tutor primeiro' : pets.length === 0 ? 'Nenhum pet ativo' : 'Sem pet vinculado'}
              </option>
              {pets.map((pet) => (
                <option key={pet.id} value={pet.id}>
                  {pet.name} · {pet.species}
                </option>
              ))}
            </SelectInput>

            <SelectInput
              label="Forma de pagamento"
              value={paymentMethod}
              onChange={(event) => setPaymentMethod(event.target.value as PaymentMethod)}
              required
              disabled={isSubmitting}
            >
              {(Object.keys(PAYMENT_METHOD_LABELS) as PaymentMethod[]).map((method) => (
                <option key={method} value={method}>
                  {PAYMENT_METHOD_LABELS[method]}
                </option>
              ))}
            </SelectInput>
          </div>

          <div className="mt-6 rounded-[var(--radius-control)] border border-line bg-elevated p-4">
            <h3 className="text-caption font-semibold text-ink">Adicionar produto</h3>
            <div className="mt-3 grid gap-3 sm:grid-cols-[minmax(0,1fr)_7rem_auto] sm:items-end">
              <SelectInput
                label="Produto"
                value={selectedProductId}
                onChange={(event) => setSelectedProductId(event.target.value)}
                disabled={catalogState.isLoading || isSubmitting}
              >
                <option value="">Selecione um produto</option>
                {availableProducts.map((product) => (
                  <option key={product.id} value={product.id}>
                    {product.name} · {formatCurrency(product.price)} · {product.stock_quantity}{' '}
                    {product.unit}
                  </option>
                ))}
              </SelectInput>
              <TextInput
                label="Qtd."
                type="number"
                min={1}
                step={1}
                value={productQuantity}
                onChange={(event) => setProductQuantity(event.target.value)}
                disabled={isSubmitting}
              />
              <Button variant="secondary" onClick={handleAddProduct} disabled={isSubmitting || !selectedProduct}>
                <Plus aria-hidden="true" className="size-4" />
                Adicionar
              </Button>
            </div>
          </div>

          <div className="mt-4 rounded-[var(--radius-control)] border border-line bg-elevated p-4">
            <h3 className="text-caption font-semibold text-ink">Adicionar serviço concluído</h3>
            <p className="mt-1 text-micro text-ink-tertiary">
              Apenas agendamentos com status Concluído podem ser vendidos e cada um pode ser vendido uma vez.
            </p>
            <div className="mt-3 grid gap-3 sm:grid-cols-[10rem_minmax(0,1fr)_auto] sm:items-end">
              <div>
                <label htmlFor="service-date" className="mb-1.5 block text-caption font-semibold text-ink">
                  Data do atendimento
                </label>
                <input
                  id="service-date"
                  type="date"
                  value={serviceDate}
                  onChange={(event) => {
                    setServiceDate(event.target.value)
                    setSelectedAppointmentId('')
                  }}
                  className={controlClass(false)}
                  disabled={isSubmitting}
                />
              </div>
              <SelectInput
                label="Agendamento concluído"
                value={selectedAppointmentId}
                onChange={(event) => setSelectedAppointmentId(event.target.value)}
                hint={completedState.isLoading ? 'Carregando...' : undefined}
                disabled={completedState.isLoading || isSubmitting}
              >
                <option value="">
                  {completedState.isLoading
                    ? 'Carregando...'
                    : availableAppointments.length === 0
                      ? 'Nenhum atendimento concluído nesta data'
                      : 'Selecione o atendimento'}
                </option>
                {availableAppointments.map((appointment) => (
                  <option key={appointment.id} value={appointment.id}>
                    {appointment.pet.name} · {appointment.service.name} · {appointment.tutor.name}
                  </option>
                ))}
              </SelectInput>
              <Button
                variant="secondary"
                onClick={handleAddService}
                disabled={isSubmitting || !selectedAppointmentId}
              >
                <Plus aria-hidden="true" className="size-4" />
                Adicionar
              </Button>
            </div>
          </div>

          <div className="mt-6">
            <h3 className="text-caption font-semibold text-ink">Itens da venda</h3>
            {items.length === 0 ? (
              <p className="mt-2 rounded-[var(--radius-control)] border border-dashed border-line px-4 py-6 text-center text-caption text-ink-tertiary">
                Nenhum item adicionado ainda.
              </p>
            ) : (
              <ul className="mt-2 divide-y divide-line rounded-[var(--radius-control)] border border-line">
                {items.map((item, index) => (
                  <li key={item.item_type === 'product' ? `p-${item.product_id}` : `s-${item.appointment_id}`} className="flex flex-wrap items-center justify-between gap-3 px-3.5 py-3">
                    <div className="min-w-0 flex-1">
                      <p className="text-caption font-semibold text-ink">{item.name}</p>
                      <p className="text-micro text-ink-tertiary">
                        {item.item_type === 'product'
                          ? `Produto · ${item.quantity} x ${formatCurrency(item.unit_price)}`
                          : `Serviço · ${item.tutor_name}`}
                      </p>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="text-caption font-semibold text-ink">
                        {item.unit_price
                          ? formatCurrency(itemSubtotal(item).toFixed(2))
                          : 'Preço no servidor'}
                      </span>
                      <button
                        type="button"
                        onClick={() => removeItem(index)}
                        aria-label={`Remover ${item.name}`}
                        className="inline-flex size-11 items-center justify-center rounded-full text-ink-tertiary hover:bg-danger/10 hover:text-danger focus-visible:outline-none focus-visible:shadow-[var(--shadow-focus-ring)]"
                      >
                        <Trash2 aria-hidden="true" className="size-4" />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-between gap-4 rounded-[var(--radius-control)] bg-elevated px-4 py-3">
            <div>
              <p className="text-micro text-ink-tertiary">Total estimado</p>
              <p className="font-heading text-[1.5rem] font-semibold leading-tight text-ink">
                {formatCurrency(estimatedTotal.toFixed(2))}
              </p>
            </div>
            <Button type="submit" disabled={isSubmitting || items.length === 0}>
              {isSubmitting ? (
                <>
                  <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
                  Finalizando...
                </>
              ) : (
                'Finalizar venda'
              )}
            </Button>
          </div>
        </form>

        <div className="space-y-6">
          <section className="rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)] sm:p-6">
            <h2 className="font-heading text-[1.375rem] font-semibold text-ink">Consultar venda</h2>
            <p className="mt-0.5 text-micro text-ink-tertiary">
              Informe o ID de uma venda para ver os detalhes {isAdmin ? 'e, se preciso, cancelá-la.' : '.'}
            </p>
            <form onSubmit={handleLookup} noValidate className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
              <TextInput
                label="ID da venda"
                value={lookupId}
                onChange={(event) => setLookupId(event.target.value)}
                placeholder="00000000-0000-0000-0000-000000000000"
                error={lookupError || undefined}
                containerClassName="min-w-0 flex-1"
                disabled={isLookingUp}
              />
              <Button type="submit" variant="secondary" disabled={isLookingUp}>
                {isLookingUp ? (
                  <LoaderCircle aria-hidden="true" className="size-4 animate-spin" />
                ) : (
                  <Search aria-hidden="true" className="size-4" />
                )}
                Consultar
              </Button>
            </form>
          </section>

          <section className="rounded-[var(--radius-feature)] border border-line bg-card p-5 shadow-[var(--shadow-card)] sm:p-6">
            <h2 className="font-heading text-[1.375rem] font-semibold text-ink">Como funciona</h2>
            <ul className="mt-3 space-y-2.5 text-caption text-ink-secondary">
              <li>• Produtos dão baixa automática no estoque ao finalizar a venda.</li>
              <li>• Serviços usam agendamentos concluídos e o preço vigente pelo porte do pet.</li>
              <li>
                • O cancelamento (somente Admin) devolve o estoque, gera estorno e permanece no
                histórico.
              </li>
              <li>• A venda gera automaticamente uma receita no Financeiro.</li>
            </ul>
          </section>
        </div>
      </div>

      <ConfirmDialog
        open={cancelOpen}
        title="Cancelar venda?"
        description="A venda será marcada como cancelada, o estoque dos produtos será devolvido e um estorno financeiro será registrado. Esta ação não pode ser desfeita."
        confirmLabel="Cancelar venda"
        cancelLabel="Manter venda"
        tone="danger"
        isLoading={isCancelling}
        onClose={() => setCancelOpen(false)}
        onConfirm={() => void handleCancelSale()}
      />
    </div>
  )
}
