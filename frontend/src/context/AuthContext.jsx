import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'

import { SESSION_EXPIRED_EVENT, tokenStorage } from '../api/client'
import { authApi } from '../api/endpoints'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [currentUser, setCurrentUser] = useState(null)
  // True until we know whether a stored token is still valid (avoids a login-page flash).
  const [isCheckingSession, setIsCheckingSession] = useState(true)

  useEffect(() => {
    async function restoreSession() {
      if (!tokenStorage.getAccessToken()) {
        setIsCheckingSession(false)
        return
      }
      try {
        setCurrentUser(await authApi.me())
      } catch {
        tokenStorage.clear()
      } finally {
        setIsCheckingSession(false)
      }
    }
    restoreSession()

    const handleSessionExpired = () => setCurrentUser(null)
    window.addEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired)
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired)
  }, [])

  const login = useCallback(async (email, password) => {
    tokenStorage.save(await authApi.login(email, password))
    const user = await authApi.me()
    setCurrentUser(user)
    return user
  }, [])

  const register = useCallback(
    async (registration) => {
      await authApi.register(registration)
      return login(registration.email, registration.password)
    },
    [login],
  )

  const logout = useCallback(() => {
    tokenStorage.clear()
    setCurrentUser(null)
  }, [])

  const value = useMemo(
    () => ({ currentUser, isCheckingSession, login, register, logout }),
    [currentUser, isCheckingSession, login, register, logout],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}
