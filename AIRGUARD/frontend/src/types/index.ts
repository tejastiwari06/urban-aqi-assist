// API types matching backend schemas

export interface User {
  id: string
  full_name: string
  email: string
  phone: string | null
  is_email_verified: boolean
  is_phone_verified: boolean
  is_fully_verified: boolean
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user: User
}

export interface RegisterResponse {
  user_id: string
  message: string
  email_verification_required: boolean
  phone_verification_required: boolean
}

export interface PollutantData {
  pollutant: string
  display_name: string
  value: number
  unit: string
  sub_index?: number
}

export interface AirQualityData {
  provider: string
  provider_measurement_type: 'observed' | 'modelled' | 'forecast'
  latitude: number
  longitude: number
  location_name?: string
  aqi_value?: number
  aqi_index_system?: string
  aqi_category?: string
  measurement_time: string
  retrieved_at: string
  is_forecast: boolean
  pollutants: PollutantData[]
  data_age_seconds?: number
  is_stale?: boolean
  is_cached?: boolean
}

export interface CurrentAQIResponse {
  data?: AirQualityData
  status: 'ok' | 'stale' | 'unavailable' | 'unconfigured'
  message?: string
  fallback_used: boolean
  fallback_provider?: string
}

export interface ForecastHour {
  time: string
  aqi_value?: number
  aqi_category?: string
  pollutants: PollutantData[]
}

export interface ForecastResponse {
  provider: string
  location_name?: string
  hourly: ForecastHour[]
  generated_at: string
  is_model_based: boolean
  model_note: string
}

export interface HistoricalPoint {
  time: string
  aqi_value?: number
  aqi_category?: string
  pm25?: number
  pm10?: number
  no2?: number
  provider?: string
  is_model_based?: boolean
  aqi_index?: string
}

export interface HistoryResponse {
  provider: string
  location_name?: string
  data: HistoricalPoint[]
  from_time: string
  to_time: string
  total_records: number
  is_model_based?: boolean
  aqi_index?: string
  note?: string
}

export type SavedLocation = LocationResponse
export type AQIHistory = HistoricalPoint


export interface LocationResponse {
  id: string
  name: string
  display_name?: string
  latitude: number
  longitude: number
  city?: string
  state?: string
  country?: string
  country_code?: string
  is_primary: boolean
  is_current_location: boolean
  created_at: string
}

export interface MonitoringStatusResponse {
  is_enabled: boolean
  monitoring_location?: LocationResponse
  interval_minutes: number
  aqi_threshold: number
  notify_email: boolean
  notify_sms: boolean
  quiet_hours_start?: string
  quiet_hours_end?: string
  cooldown_minutes: number
  last_check_at?: string
  next_check_at?: string
  last_known_aqi?: number
  last_known_category?: string
}

export interface AlertEvent {
  id: string
  event_type: string
  aqi_value?: number
  aqi_category?: string
  aqi_index_system?: string
  location_name?: string
  created_at: string
  channels_notified: string[]
  delivery_summary?: string
}

export interface AlertsListResponse {
  items: AlertEvent[]
  total: number
  page: number
  page_size: number
}

export interface NotificationDelivery {
  id: string
  channel: string
  recipient: string
  status: string
  provider?: string
  attempt_count: number
  last_error?: string
  created_at: string
  updated_at: string
}

export interface ApiError {
  error: string
  code: string
}

// AQI classification helpers
export const AQI_CATEGORIES_IN = [
  { min: 0, max: 50, label: 'Good', color: '#00b050', bg: 'bg-green-500/20', text: 'text-green-400' },
  { min: 51, max: 100, label: 'Satisfactory', color: '#a8e05f', bg: 'bg-lime-500/20', text: 'text-lime-400' },
  { min: 101, max: 200, label: 'Moderately Polluted', color: '#ffff00', bg: 'bg-yellow-500/20', text: 'text-yellow-400' },
  { min: 201, max: 300, label: 'Poor', color: '#ff7e00', bg: 'bg-orange-500/20', text: 'text-orange-400' },
  { min: 301, max: 400, label: 'Very Poor', color: '#8f3f97', bg: 'bg-purple-500/20', text: 'text-purple-400' },
  { min: 401, max: 500, label: 'Severe', color: '#7e0023', bg: 'bg-red-900/30', text: 'text-red-300' },
]

export const AQI_CATEGORIES_US = [
  { min: 0, max: 50, label: 'Good', color: '#00e400', bg: 'bg-green-500/20', text: 'text-green-400' },
  { min: 51, max: 100, label: 'Moderate', color: '#ffff00', bg: 'bg-yellow-500/20', text: 'text-yellow-400' },
  { min: 101, max: 150, label: 'Unhealthy for Sensitive Groups', color: '#ff7e00', bg: 'bg-orange-500/20', text: 'text-orange-400' },
  { min: 151, max: 200, label: 'Unhealthy', color: '#ff0000', bg: 'bg-red-500/20', text: 'text-red-400' },
  { min: 201, max: 300, label: 'Very Unhealthy', color: '#8f3f97', bg: 'bg-purple-500/20', text: 'text-purple-400' },
  { min: 301, max: 500, label: 'Hazardous', color: '#7e0023', bg: 'bg-red-900/30', text: 'text-red-300' },
]

export function getAQICategory(aqi: number, system?: string) {
  const categories = system === 'IN_CPCB' ? AQI_CATEGORIES_IN : AQI_CATEGORIES_US
  return categories.find(c => aqi >= c.min && aqi <= c.max) || categories[categories.length - 1]
}
