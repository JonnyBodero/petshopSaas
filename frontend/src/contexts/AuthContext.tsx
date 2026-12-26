import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { isAxiosError } from 'axios'
import {
  clearSession,
  fetchMe,
  getStoredMustChangePassword,
  getStoredUser,
  hasStoredToken,
  saveSession,
  updateStoredUser,
  type AuthUser,
  type LoginResponse,
} from '../api/auth'
import { AUTH_STORAGE_KEYS, UNAUTHORIZED_EVENT } from '../api/client'
import { AuthContext, type AuthContextValue } from './auth'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(() =>
    hasStoredToken() ? getStoredUser() : null,
  )
  const [mustChangePassword, setMustChangePassword] = useState<boolean>(() =>
    hasStoredToken() ? getStoredMustChangePassword() : false,
  )
  const [isBootstrapping, setIsBootstrapping] = useState<boolean>(() => hasStoredToken())
  const [loggedOutExplicitly, setLoggedOutExplicitly] = useState(false)

  useEffect(() => {
    if (!hasStoredToken()) {
      return
    }

    let active = true
    fetchMe()
      .then((me) => {
        if (!active) {
          return
        }
        updateStoredUser(me)
        setUser(me)
        setMustChangePassword(me.must_change_password)
      })
      .catch((error: unknown) => {
        if (!active) {
          return
        }
        if (isAxiosError(error) && error.response?.status === 401) {
          clearSession()
          setUser(null)
          setMustChangePassword(false)
        }
      })
      .finally(() => {
        if (active) {
          setIsBootstrapping(false)
        }
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    function handleUnauthorized() {
      clearSession()
      setUser(null)
      setMustChangePassword(false)
      setLoggedOutExplicitly(false)
    }

    window.addEventListener(UNAUTHORIZED_EVENT, handleUnauthorized)
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, handleUnauthorized)
  }, [])

  const login = useCallback((response: LoginResponse) => {
    saveSession(response)
    setUser(response.user)
    setMustChangePassword(response.must_change_password)
    setLoggedOutExplicitly(false)
  }, [])

  const logout = useCallback(() => {
    clearSession()
    setUser(null)
    setMustChangePassword(false)
    setLoggedOutExplicitly(true)
  }, [])

  const refreshUser = useCallback(async () => {
    const me = await fetchMe()
    updateStoredUser(me)
    setUser(me)
    setMustChangePassword(me.must_change_password)
  }, [])

  const markPasswordChanged = useCallback(() => {
    setMustChangePassword(false)
    setUser((current) => (current ? { ...current, must_change_password: false } : current))
    const storedUser = getStoredUser()
    if (storedUser) {
      updateStoredUser({ ...storedUser, must_change_password: false })
    } else {
      try {
        window.localStorage.setItem(AUTH_STORAGE_KEYS.mustChangePassword, 'false')
      } catch {
        // Sessão em memória já foi atualizada.
      }
    }
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isBootstrapping,
      mustChangePassword,
      loggedOutExplicitly,
      login,
      logout,
      refreshUser,
      markPasswordChanged,
    }),
    [
      user,
      isBootstrapping,
      mustChangePassword,
      loggedOutExplicitly,
      login,
      logout,
      refreshUser,
      markPasswordChanged,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
