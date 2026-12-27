import { apiClient } from './client'
import type { AuthUser, UserRole } from './auth'
import type { Paginated } from './types'

export interface UserRecord extends AuthUser {}

export interface CreateUserPayload {
  name: string
  email: string
  password: string
  role: UserRole
}

export interface UpdateUserPayload {
  name?: string
  role?: UserRole
}

export interface PasswordResetResult {
  user_id: string
  temporary_password: string
  must_change_password: boolean
}

export interface ProfessionalSummary {
  id: string
  name: string
}

const PROFESSIONALS_CACHE_KEY = 'petshop-professionals-cache'

export async function listUsers(
  params: { include_inactive?: boolean; limit?: number; offset?: number } = {},
): Promise<Paginated<UserRecord>> {
  const { data } = await apiClient.get<Paginated<UserRecord>>('/api/v1/users', { params })
  return data
}

export async function createUser(payload: CreateUserPayload): Promise<UserRecord> {
  const { data } = await apiClient.post<UserRecord>('/api/v1/users', payload)
  return data
}

export async function updateUser(userId: string, payload: UpdateUserPayload): Promise<UserRecord> {
  const { data } = await apiClient.patch<UserRecord>(`/api/v1/users/${userId}`, payload)
  return data
}

export async function deactivateUser(userId: string): Promise<UserRecord> {
  const { data } = await apiClient.post<UserRecord>(`/api/v1/users/${userId}/deactivate`)
  return data
}

export async function reactivateUser(userId: string): Promise<UserRecord> {
  const { data } = await apiClient.post<UserRecord>(`/api/v1/users/${userId}/reactivate`)
  return data
}

export async function resetUserPassword(userId: string): Promise<PasswordResetResult> {
  const { data } = await apiClient.post<PasswordResetResult>(
    `/api/v1/users/${userId}/reset-password`,
  )
  return data
}

/** Guarda nomes de profissionais ativos para uso em selects de agenda no mesmo navegador. */
export function cacheProfessionals(users: UserRecord[]): void {
  try {
    const professionals: ProfessionalSummary[] = users
      .filter((user) => user.role === 'professional' && user.is_active)
      .map((user) => ({ id: user.id, name: user.name }))
    window.localStorage.setItem(PROFESSIONALS_CACHE_KEY, JSON.stringify(professionals))
  } catch {
    // Cache é apenas conveniência.
  }
}

export function getCachedProfessionals(): ProfessionalSummary[] {
  try {
    const raw = window.localStorage.getItem(PROFESSIONALS_CACHE_KEY)
    if (!raw) {
      return []
    }
    const parsed: unknown = JSON.parse(raw)
    if (Array.isArray(parsed)) {
      return parsed.filter(
        (item): item is ProfessionalSummary =>
          typeof item === 'object' &&
          item !== null &&
          typeof (item as ProfessionalSummary).id === 'string' &&
          typeof (item as ProfessionalSummary).name === 'string',
      )
    }
  } catch {
    return []
  }
  return []
}
