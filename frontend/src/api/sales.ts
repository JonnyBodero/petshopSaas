import { apiClient } from './client'

export type PaymentMethod = 'cash' | 'pix' | 'debit_card' | 'credit_card'
export type SaleStatus = 'finalizada' | 'cancelada'

export interface SaleItem {
  id: string
  item_type: 'product' | 'service'
  product_id: string | null
  appointment_id: string | null
  description: string
  quantity: number
  unit_price: string
  subtotal: string
}

export interface Sale {
  id: string
  tutor_id: string | null
  pet_id: string | null
  payment_method: PaymentMethod
  total_amount: string
  status: SaleStatus
  created_by_user_id: string
  created_at: string
  cancelled_at: string | null
  cancelled_by_user_id: string | null
  items: SaleItem[]
}

export type SaleItemPayload =
  | { item_type: 'product'; product_id: string; quantity: number }
  | { item_type: 'service'; appointment_id: string }

export interface SalePayload {
  tutor_id?: string
  pet_id?: string
  payment_method: PaymentMethod
  items: SaleItemPayload[]
}

export async function createSale(payload: SalePayload): Promise<Sale> {
  const { data } = await apiClient.post<Sale>('/api/v1/sales', payload)
  return data
}

export async function getSale(saleId: string): Promise<Sale> {
  const { data } = await apiClient.get<Sale>(`/api/v1/sales/${saleId}`)
  return data
}

export async function cancelSale(saleId: string): Promise<Sale> {
  const { data } = await apiClient.post<Sale>(`/api/v1/sales/${saleId}/cancel`)
  return data
}

export const PAYMENT_METHOD_LABELS: Record<PaymentMethod, string> = {
  cash: 'Dinheiro',
  pix: 'Pix',
  debit_card: 'Cartão de débito',
  credit_card: 'Cartão de crédito',
}

export const SALE_STATUS_LABELS: Record<SaleStatus, string> = {
  finalizada: 'Finalizada',
  cancelada: 'Cancelada',
}
