import { apiClient, AUTH_STORAGE_KEYS } from './client'

export type UserRole = 'admin' | 'attendant' | 'professional'

export interface AuthUser {
  id: string
  name: string
  email: string
  role: UserRole
  is_active: boolean
  must_change_password: boolean
}

export interface LoginPayload {
  email: string
  password: string
}

export interface LoginResponse {
  access_token: string
  token_type?: string
  expires_in: number
  must_change_password: boolean
  user: AuthUser
}

export interface ChangePasswordPayload {
  current_password: string
  new_password: string
}

export interface ApiErrorDetail {
  field?: string
  message?: string
}

export interface ApiErrorEnvelope {
  code?: string
  message?: string
  errors?: ApiErrorDetail[]
}

export async function loginRequest(payload: LoginPayload): Promise<LoginResponse> {
  // O login é público e não deve carregar sessão antiga: envia somente e-mail e senha.
  const { data } = await apiClient.post<LoginResponse>('/api/v1/auth/login', payload, {
    skipAuth: true,
  })
  return data
}

export async function fetchMe(): Promise<AuthUser> {
  const { data } = await apiClient.get<AuthUser>('/api/v1/auth/me')
  return data
}

export async function changePasswordRequest(payload: ChangePasswordPayload): Promise<void> {
  await apiClient.post('/api/v1/auth/change-password', payload)
}

function extractTenantIdFromToken(token: string): string | null {
  const segments = token.split('.')
  if (segments.length !== 3) {
    return null
  }

  try {
    const base64 = segments[1].replace(/-/g, '+').replace(/_/g, '/')
    const paddingLength = (4 - (base64.length % 4)) % 4
    const decoded = window.atob(base64.padEnd(base64.length + paddingLength, '='))
    const payload: unknown = JSON.parse(decoded)

    if (typeof payload === 'object' && payload !== null && 'tenant_id' in payload) {
      const tenantId = (payload as { tenant_id?: unknown }).tenant_id
      return typeof tenantId === 'string' && tenantId.length > 0 ? tenantId : null
    }
  } catch {
    return null
  }

  return null
}

export function saveSession(response: LoginResponse): void {
  try {
    window.localStorage.setItem(AUTH_STORAGE_KEYS.token, response.access_token)

    const tenantId = extractTenantIdFromToken(response.access_token)
    if (tenantId) {
      window.localStorage.setItem(AUTH_STORAGE_KEYS.tenantId, tenantId)
    } else {
      window.localStorage.removeItem(AUTH_STORAGE_KEYS.tenantId)
    }

    window.localStorage.setItem(AUTH_STORAGE_KEYS.user, JSON.stringify(response.user))
    window.localStorage.setItem(
      AUTH_STORAGE_KEYS.mustChangePassword,
      String(response.must_change_password),
    )
  } catch {
    // Falha de armazenamento não deve interromper o fluxo de login.
  }
}

export function updateStoredUser(user: AuthUser): void {
  try {
    window.localStorage.setItem(AUTH_STORAGE_KEYS.user, JSON.stringify(user))
    window.localStorage.setItem(
      AUTH_STORAGE_KEYS.mustChangePassword,
      String(user.must_change_password),
    )
  } catch {
    // Sessão em memória continua válida.
  }
}

export function clearSession(): void {
  try {
    window.localStorage.removeItem(AUTH_STORAGE_KEYS.token)
    window.localStorage.removeItem(AUTH_STORAGE_KEYS.tenantId)
    window.localStorage.removeItem(AUTH_STORAGE_KEYS.user)
    window.localStorage.removeItem(AUTH_STORAGE_KEYS.mustChangePassword)
  } catch {
    // Sem localStorage não há sessão persistida para limpar.
  }
}

export function hasStoredToken(): boolean {
  try {
    return Boolean(window.localStorage.getItem(AUTH_STORAGE_KEYS.token))
  } catch {
    return false
  }
}

export function getStoredUser(): AuthUser | null {
  try {
    const raw = window.localStorage.getItem(AUTH_STORAGE_KEYS.user)
    if (!raw) {
      return null
    }
    const parsed: unknown = JSON.parse(raw)
    if (
      typeof parsed === 'object' &&
      parsed !== null &&
      typeof (parsed as AuthUser).id === 'string' &&
      typeof (parsed as AuthUser).name === 'string' &&
      typeof (parsed as AuthUser).email === 'string' &&
      typeof (parsed as AuthUser).role === 'string'
    ) {
      return parsed as AuthUser
    }
  } catch {
    return null
  }
  return null
}

export function getStoredMustChangePassword(): boolean {
  try {
    return (
      window.localStorage.getItem(AUTH_STORAGE_KEYS.mustChangePassword) === 'true' ||
      Boolean(getStoredUser()?.must_change_password)
    )
  } catch {
    return false
  }
}

export const ROLE_LABELS: Record<UserRole, string> = {
  admin: 'Admin',
  attendant: 'Atendente',
  professional: 'Profissional',
}
