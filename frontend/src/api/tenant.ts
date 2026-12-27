import { apiClient } from './client'

export interface Tenant {
  id: string
  name: string
  timezone: string
}

export interface TenantUpdatePayload {
  name?: string
  timezone?: string
}

export async function getTenant(): Promise<Tenant> {
  const { data } = await apiClient.get<Tenant>('/api/v1/tenant')
  return data
}

export async function updateTenant(payload: TenantUpdatePayload): Promise<Tenant> {
  const { data } = await apiClient.patch<Tenant>('/api/v1/tenant', payload)
  return data
}
