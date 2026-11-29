import axios, { AxiosError } from 'axios'
import toast from 'react-hot-toast'

const BASE_URL = (import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export const api = axios.create({
  baseURL: `${BASE_URL}/api/v1`,
  headers: { 'Content-Type': 'application/json' },
  timeout: 60000, // 60s to accommodate Render free-tier cold starts
})

// Token storage in sessionStorage (persists across reloads within browser session)
let _accessToken: string | null = typeof window !== 'undefined' ? (sessionStorage.getItem('airguard_token') || localStorage.getItem('airguard_token')) : null

export function setAccessToken(token: string | null) {
  _accessToken = token
  if (typeof window !== 'undefined') {
    if (token) {
      sessionStorage.setItem('airguard_token', token)
      localStorage.setItem('airguard_token', token)
    } else {
      sessionStorage.removeItem('airguard_token')
      localStorage.removeItem('airguard_token')
    }
  }
}

export function getAccessToken() {
  if (!_accessToken && typeof window !== 'undefined') {
    _accessToken = sessionStorage.getItem('airguard_token') || localStorage.getItem('airguard_token')
  }
  return _accessToken
}

// Request interceptor: attach Bearer token
api.interceptors.request.use((config) => {
  if (_accessToken) {
    config.headers.Authorization = `Bearer ${_accessToken}`
  }
  return config
})

// Response interceptor: handle auth errors
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401) {
      _accessToken = null
      // Redirect to login if not already there
      if (!window.location.pathname.startsWith('/auth')) {
        window.location.href = '/auth/login'
      }
    }
    return Promise.reject(error)
  }
)

// API client functions
export const authApi = {
  register: (data: {
    full_name: string
    email: string
    phone?: string
    password: string
    password_confirm: string
    consent_communications: boolean
    consent_alerts: boolean
  }) => api.post('/auth/register', data),

  verifyEmail: (user_id: string, otp: string) =>
    api.post('/auth/verify-email', { user_id, otp }),

  verifyPhone: (user_id: string, otp: string) =>
    api.post('/auth/verify-phone', { user_id, otp }),

  resendOTP: (user_id: string, channel: 'email' | 'phone') =>
    api.post('/auth/resend-otp', { user_id, channel }),

  login: (email: string, password: string) =>
    api.post('/auth/login', { email, password }),

  logout: () => api.post('/auth/logout'),

  me: () => api.get('/auth/me'),

  forgotPassword: (email: string) =>
    api.post('/auth/forgot-password', { email }),

  resetPassword: (token: string, new_password: string, new_password_confirm: string) =>
    api.post('/auth/reset-password', { token, new_password, new_password_confirm }),
}

export const airQualityApi = {
  getCurrent: (lat: number, lon: number, locationName?: string, forceRefresh = false) =>
    api.get('/air-quality/current', {
      params: { lat, lon, location_name: locationName, force_refresh: forceRefresh },
    }),

  current: (lat: number, lon: number, locationName?: string, forceRefresh = false) =>
    api.get('/air-quality/current', {
      params: { lat, lon, location_name: locationName, force_refresh: forceRefresh },
    }),

  getForecast: (lat: number, lon: number, hours = 48) =>
    api.get('/air-quality/forecast', { params: { lat, lon, hours } }),

  forecast: (lat: number, lon: number, hours = 48) =>
    api.get('/air-quality/forecast', { params: { lat, lon, hours } }),

  getHistory: (lat: number, lon: number, days = 7) =>
    api.get('/air-quality/history', { params: { lat, lon, days } }),

  history: (lat: number, lon: number, hoursOrDays = 7) => {
    const days = hoursOrDays > 30 ? Math.ceil(hoursOrDays / 24) : hoursOrDays
    return api.get('/air-quality/history', { params: { lat, lon, days } })
  },
}

export const locationsApi = {
  list: () => api.get('/locations'),

  create: (data: {
    name: string
    latitude: number
    longitude: number
    display_name?: string
    city?: string
    state?: string
    country?: string
    country_code?: string
    is_primary?: boolean
    is_current_location?: boolean
  }) => api.post('/locations', data),

  update: (id: string, data: { name?: string; is_primary?: boolean }) =>
    api.patch(`/locations/${id}`, data),

  delete: (id: string) => api.delete(`/locations/${id}`),

  reverseGeocode: (lat: number, lon: number) =>
    api.get('/locations/reverse-geocode', { params: { lat, lon } }),

  search: (q: string) =>
    api.get('/locations/search', { params: { q } }),
}

export const monitoringApi = {
  getStatus: () => api.get('/monitoring/status'),

  updatePreferences: (data: {
    is_enabled?: boolean
    monitoring_location_id?: string
    interval_minutes?: number
    aqi_threshold?: number
    notify_email?: boolean
    notify_sms?: boolean
    quiet_hours_start?: string
    quiet_hours_end?: string
    cooldown_minutes?: number
  }) => api.patch('/monitoring/preferences', data),

  enable: () => api.post('/monitoring/enable'),
  disable: () => api.post('/monitoring/disable'),
}

export const alertsApi = {
  list: (page = 1, pageSize = 20) =>
    api.get('/alerts', { params: { page, page_size: pageSize } }),

  get: (id: string) => api.get(`/alerts/${id}`),

  sendTest: (channel: 'email' | 'sms' | 'both') =>
    api.post('/alerts/test', { channel }),
}

export const settingsApi = {
  get: () => api.get('/settings'),
  updateProfile: (data: { full_name?: string }) => api.patch('/settings/profile', data),
  deleteAccount: () => api.delete('/settings/account'),
}

// Error extraction helper
export function extractApiError(error: unknown): string {
  if (error instanceof AxiosError) {
    if (error.code === 'ERR_NETWORK' || error.message === 'Network Error') {
      const target = error.config?.baseURL ? `${error.config.baseURL}${error.config.url || ''}` : `${BASE_URL}/api/v1`
      return `Cannot reach server at ${target}. Please verify your Render Backend URL.`
    }
    return error.response?.data?.detail || error.response?.data?.error || error.message
  }
  return 'An unexpected error occurred'
}
