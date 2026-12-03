
import { createContext, useContext, useEffect, useState } from 'react'
import { api, initializeCSRF } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [auth, setAuth] = useState({
    loading: true,
    authenticated: false,
    is_staff: false,
  })

  async function refresh() {
    try {
      const { data } = await api.get('/api/auth/status/')
      setAuth({ ...data, loading: false })
    } catch {
      setAuth({
        loading: false,
        authenticated: false,
        is_staff: false,
      })
    }
  }

  async function login(identifier, password) {
    await initializeCSRF()

    const { data } = await api.post('/api/auth/login/', {
      identifier,
      username: identifier,
      password,
    })

    await refresh()
    return data
  }

  async function register(payload) {
    await initializeCSRF()

    const { data } = await api.post('/api/auth/register/', payload)

    await refresh()
    return data
  }

  async function logout() {
    await initializeCSRF()

    await api.post('/api/auth/logout/')

    setAuth({
      loading: false,
      authenticated: false,
      is_staff: false,
    })
  }

  useEffect(() => {
    async function initialize() {
      try {
        await initializeCSRF()
        await refresh()
      } catch (error) {
        console.error('CSRF initialization failed:', error)

        setAuth({
          loading: false,
          authenticated: false,
          is_staff: false,
        })
      }
    }

    initialize()
  }, [])

  return (
    <AuthContext.Provider
      value={{
        ...auth,
        refresh,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
