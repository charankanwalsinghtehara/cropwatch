
import axios from 'axios'

let csrfToken = ''

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'https://cropwatch-prtj.onrender.com',
  withCredentials: true,
})

// Fetch CSRF token from Django backend
export async function initializeCSRF() {
  const { data } = await api.get('/api/auth/csrf/')
  csrfToken = data.csrfToken
  return csrfToken
}

// Automatically attach CSRF token to POST, PUT, PATCH and DELETE requests
api.interceptors.request.use((config) => {
  const method = (config.method || 'get').toLowerCase()

  if (['post', 'put', 'patch', 'delete'].includes(method)) {
    config.headers = config.headers || {}
    config.headers['X-CSRFToken'] = csrfToken
  }

  return config
})
