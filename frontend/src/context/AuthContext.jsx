import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { apiRequest, getAuthToken, setAuthToken, setUnauthorizedHandler } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [currentUser, setCurrentUser] = useState(null)
  const [loading, setLoading] = useState(() => Boolean(getAuthToken()))
  const [sessionNotice, setSessionNotice] = useState('')
  const [shareTargets, setShareTargets] = useState([])

  const clearSession = useCallback((notice = '') => {
    setAuthToken(null)
    setCurrentUser(null)
    setShareTargets([])
    if (notice) {
      setSessionNotice(notice)
    }
  }, [])

  useEffect(() => {
    setUnauthorizedHandler((message) => {
      clearSession(message || 'Your session has expired. Please sign in again.')
    })
    return () => setUnauthorizedHandler(null)
  }, [clearSession])

  useEffect(() => {
    let cancelled = false
    const token = getAuthToken()
    if (!token) {
      setLoading(false)
      return undefined
    }

    apiRequest('/api/auth/me', { notifyOnUnauthorized: false })
      .then((user) => {
        if (!cancelled) {
          setCurrentUser(user)
          setSessionNotice('')
        }
      })
      .catch((err) => {
        if (!cancelled) {
          clearSession(err?.message || 'Session expired. Please sign in again.')
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [clearSession])

  const refreshShareTargets = useCallback(async () => {
    if (!getAuthToken()) {
      setShareTargets([])
      return []
    }
    const list = await apiRequest('/api/users/share-targets')
    setShareTargets(list)
    return list
  }, [])

  const signup = useCallback(async ({ name, username, email, password }) => {
    return apiRequest('/api/auth/signup', {
      method: 'POST',
      auth: false,
      notifyOnUnauthorized: false,
      body: {
        name: name.trim(),
        username: username.trim().toLowerCase(),
        email: email.trim().toLowerCase(),
        password,
      },
    })
  }, [])

  const login = useCallback(async (username, password) => {
    const response = await apiRequest('/api/auth/login', {
      method: 'POST',
      auth: false,
      notifyOnUnauthorized: false,
      body: {
        username: username.trim().toLowerCase(),
        password,
      },
    })
    setAuthToken(response.access_token)
    setCurrentUser(response.user)
    setSessionNotice('')
    return response.user
  }, [])

  const logout = useCallback(async () => {
    try {
      if (getAuthToken()) {
        await apiRequest('/api/auth/logout', {
          method: 'POST',
          notifyOnUnauthorized: false,
        })
      }
    } catch {
      // Ignore logout network/expired errors and clear client session regardless
    } finally {
      clearSession('')
    }
  }, [clearSession])

  const value = useMemo(() => ({
    currentUser,
    loading,
    sessionNotice,
    clearSessionNotice: () => setSessionNotice(''),
    shareTargets,
    refreshShareTargets,
    signup,
    login,
    logout,
  }), [currentUser, loading, sessionNotice, shareTargets, refreshShareTargets, signup, login, logout])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
