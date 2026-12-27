import { apiClient } from './client'
import type { Paginated } from './types'

export type StockMovementType = 'entry' | 'adjustment' | 'sale_out' | 'sale_return'

export interface Product {
  id: string
  name_id: string
  name: string
  sku: string | null
  category: string
  category_id: string
  price: string
  stock_quantity: number
  minimum_stock: number
  is_active: boolean
  low_stock: boolean
  unit_id: string
  unit: string
  pack_quantity: number
}

export interface StockMovement {
  id: string
  product_id: string
  movement_type: StockMovementType
  quantity_delta: number
  balance_after: number
  reason: string | null
  sale_id: string | null
  created_by_user_id: string
  created_at: string
}

export interface ProductPayload {
  name_id: string
  sku?: string | null
  category_id: string
  price: string
  stock_quantity?: number
  minimum_stock?: number
  unit_id: string
  pack_quantity: number
}

export interface ProductUpdatePayload {
  name_id: string
  sku?: string | null
  category_id: string
  price: string
  minimum_stock: number
  unit_id: string
  pack_quantity: number
}

export interface StockMovementPayload {
  movement_type: 'entry' | 'adjustment'
  quantity_delta: number
  reason: string
}

export async function listProducts(
  params: { include_inactive?: boolean; limit?: number; offset?: number } = {},
): Promise<Paginated<Product>> {
  const { data } = await apiClient.get<Paginated<Product>>('/api/v1/products', { params })
  return data
}

export async function createProduct(payload: ProductPayload): Promise<Product> {
  const { data } = await apiClient.post<Product>('/api/v1/products', payload)
  return data
}

export async function updateProduct(
  productId: string,
  payload: ProductUpdatePayload,
): Promise<Product> {
  const { data } = await apiClient.patch<Product>(`/api/v1/products/${productId}`, payload)
  return data
}

export async function deactivateProduct(productId: string): Promise<Product> {
  const { data } = await apiClient.post<Product>(`/api/v1/products/${productId}/deactivate`)
  return data
}

export async function reactivateProduct(productId: string): Promise<Product> {
  const { data } = await apiClient.post<Product>(`/api/v1/products/${productId}/reactivate`)
  return data
}

export async function listStockMovements(
  productId: string,
  params: { limit?: number; offset?: number } = {},
): Promise<Paginated<StockMovement>> {
  const { data } = await apiClient.get<Paginated<StockMovement>>(
    `/api/v1/products/${productId}/stock-movements`,
    { params },
  )
  return data
}

export async function createStockMovement(
  productId: string,
  payload: StockMovementPayload,
): Promise<StockMovement> {
  const { data } = await apiClient.post<StockMovement>(
    `/api/v1/products/${productId}/stock-movements`,
    payload,
  )
  return data
}

export const MOVEMENT_TYPE_LABELS: Record<StockMovementType, string> = {
  entry: 'Entrada',
  adjustment: 'Ajuste',
  sale_out: 'Saída por venda',
  sale_return: 'Estorno de venda',
}
