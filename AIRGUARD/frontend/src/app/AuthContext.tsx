import { createContext, useContext, useEffect, useState, ReactNode } from 'react'
import { User } from '../types'
import { authApi, setAccessToken, getAccessToken } from '../services/api'

interface AuthContextType {
  user: User | null
  isLoading: boolean
  isAuthenticated: boolean
  login: (token: string, user: User) => void
  logout: () => void
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextType | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    // On mount: check if we have a valid session via /me
    const checkSession = async () => {
      const token = getAccessToken()
      if (!token) {
        setIsLoading(false)
        return
      }
      try {
        const resp = await authApi.me()
        setUser(resp.data)
      } catch {
        setUser(null)
        setAccessToken(null)
      } finally {
        setIsLoading(false)
      }
    }
    checkSession()
  }, [])

  const login = (token: string, userData: User) => {
    setAccessToken(token)
    setUser(userData)
  }

  const logout = async () => {
    try {
      await authApi.logout()
    } catch {
      // Ignore network errors on logout; clean up local state
    }
    setAccessToken(null)
    setUser(null)
  }

  const refreshUser = async () => {
    try {
      const resp = await authApi.me()
      setUser(resp.data)
    } catch {
      setUser(null)
    }
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        isAuthenticated: !!user,
        login,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
