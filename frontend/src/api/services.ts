import { apiClient } from './client'
import type { Paginated } from './types'

export interface Service {
  id: string
  name: string
  estimated_duration_minutes: number
  price_small: string
  price_medium: string
  price_large: string
  is_active: boolean
}

export interface ServicePayload {
  name: string
  estimated_duration_minutes: number
  price_small: string
  price_medium: string
  price_large: string
}

export async function listServices(
  params: { include_inactive?: boolean; limit?: number; offset?: number } = {},
): Promise<Paginated<Service>> {
  const { data } = await apiClient.get<Paginated<Service>>('/api/v1/services', { params })
  return data
}

export async function getService(serviceId: string): Promise<Service> {
  const { data } = await apiClient.get<Service>(`/api/v1/services/${serviceId}`)
  return data
}

export async function createService(payload: ServicePayload): Promise<Service> {
  const { data } = await apiClient.post<Service>('/api/v1/services', payload)
  return data
}

export async function updateService(serviceId: string, payload: ServicePayload): Promise<Service> {
  const { data } = await apiClient.patch<Service>(`/api/v1/services/${serviceId}`, payload)
  return data
}

export async function deactivateService(serviceId: string): Promise<Service> {
  const { data } = await apiClient.post<Service>(`/api/v1/services/${serviceId}/deactivate`)
  return data
}

export async function reactivateService(serviceId: string): Promise<Service> {
  const { data } = await apiClient.post<Service>(`/api/v1/services/${serviceId}/reactivate`)
  return data
}
