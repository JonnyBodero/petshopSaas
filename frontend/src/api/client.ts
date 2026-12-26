import axios from 'axios'

export const AUTH_STORAGE_KEYS = {
  token: 'petshop-token',
  tenantId: 'petshop-tenant-id',
  user: 'petshop-user',
  mustChangePassword: 'petshop-must-change-password',
} as const

const apiBaseUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 15_000,
  headers: {
    'Content-Type': 'application/json',
  },
})

apiClient.interceptors.request.use((config) => {
  try {
    const token = window.localStorage.getItem(AUTH_STORAGE_KEYS.token)
    const tenantId = window.localStorage.getItem(AUTH_STORAGE_KEYS.tenantId)

    if (token) {
      config.headers.set('Authorization', `Bearer ${token}`)
    }

    if (tenantId) {
      config.headers.set('X-Tenant-Id', tenantId)
    }
  } catch {
    // Sem acesso ao localStorage, a requisição segue sem credenciais persistidas.
  }

  return config
})

export default apiClient
