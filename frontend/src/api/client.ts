import axios from 'axios'

declare module 'axios' {
  export interface AxiosRequestConfig {
    /** Não envia Authorization (endpoints públicos, como o login). */
    skipAuth?: boolean
  }
}

export const AUTH_STORAGE_KEYS = {
  token: 'petshop-token',
  tenantId: 'petshop-tenant-id',
  user: 'petshop-user',
  mustChangePassword: 'petshop-must-change-password',
} as const

export const UNAUTHORIZED_EVENT = 'petshop:unauthorized'

const apiBaseUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 15_000,
  headers: {
    'Content-Type': 'application/json',
  },
})

apiClient.interceptors.request.use((config) => {
  if (config.skipAuth) {
    config.headers.delete('Authorization')
    return config
  }

  try {
    const token = window.localStorage.getItem(AUTH_STORAGE_KEYS.token)

    if (token) {
      // O backend rejeita qualquer tenant_id enviado pelo cliente (inclusive X-Tenant-Id).
      // O tenant ativo é derivado exclusivamente do JWT no servidor.
      config.headers.set('Authorization', `Bearer ${token}`)
    }
  } catch {
    // Sem acesso ao localStorage, a requisição segue sem credenciais persistidas.
  }

  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (
      axios.isAxiosError(error) &&
      error.response?.status === 401 &&
      !error.config?.skipAuth
    ) {
      try {
        window.localStorage.removeItem(AUTH_STORAGE_KEYS.token)
        window.localStorage.removeItem(AUTH_STORAGE_KEYS.tenantId)
        window.localStorage.removeItem(AUTH_STORAGE_KEYS.user)
        window.localStorage.removeItem(AUTH_STORAGE_KEYS.mustChangePassword)
      } catch {
        // Armazenamento indisponível não deve mascarar o erro original.
      }
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT))
    }

    return Promise.reject(error)
  },
)

export default apiClient
