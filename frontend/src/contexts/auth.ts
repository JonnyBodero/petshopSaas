import { createContext } from 'react'
import type { AuthUser, LoginResponse } from '../api/auth'

export interface AuthContextValue {
  user: AuthUser | null
  isBootstrapping: boolean
  mustChangePassword: boolean
  /** Indica logout explícito para não reaproveitar a rota anterior no próximo login. */
  loggedOutExplicitly: boolean
  login: (response: LoginResponse) => void
  logout: () => void
  refreshUser: () => Promise<void>
  markPasswordChanged: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)
