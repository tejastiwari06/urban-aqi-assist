import { useState, useEffect, useCallback } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  MapPin, RefreshCw, AlertTriangle, Clock, Info, Activity,
  Thermometer, Wind, Droplets, Shield, TrendingUp, Bell,
} from 'lucide-react'
import { format, formatDistanceToNow } from 'date-fns'
import { airQualityApi, locationsApi, monitoringApi } from '../../services/api'
import { useAuth } from '../../app/AuthContext'
import AQIGauge from '../../components/ui/AQIGauge'
import AQIBadge from '../../components/ui/AQIBadge'
import { DashboardSkeleton, Skeleton } from '../../components/ui/Skeleton'
import { CurrentAQIResponse, LocationResponse, getAQICategory } from '../../types'
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer,
} from 'recharts'
import clsx from 'clsx'
import toast from 'react-hot-toast'

interface LocationState {
  lat: number
  lon: number
  name: string
  source: 'gps' | 'saved' | 'manual'
}

const HEALTH_ADVICE: Record<string, string[]> = {
  'Good': [
    'Air quality is excellent for all outdoor activities.',
    'No special precautions needed.',
  ],
  'Satisfactory': [
    'Air quality is acceptable.',
    'Unusually sensitive people should consider reducing prolonged outdoor exertion.',
  ],
  'Moderately Polluted': [
    'People with respiratory or heart conditions should limit outdoor activity.',
    'Consider wearing an N95/FFP2 mask for prolonged outdoor exposure.',
    'Keep windows closed during peak traffic hours.',
  ],
  'Poor': [
    'Everyone should limit prolonged outdoor exertion.',
    'Wear an N95/FFP2 mask outdoors.',
    'Sensitive individuals should stay indoors.',
    'Use air purifiers indoors if available.',
  ],
  'Very Poor': [
    'Avoid outdoor activities.',
    'Wear N95/FFP2 mask if going outside is unavoidable.',
    'Keep all windows and doors closed.',
    'Use HEPA air purifiers.',
  ],
  'Severe': [
    '⚠️ Emergency condition — stay indoors.',
    'Seal doors and windows.',
    'Use HEPA air purifiers at maximum setting.',
    'Seek medical care if experiencing respiratory symptoms.',
  ],
  'Moderate': [
    'Unusually sensitive people should consider reducing prolonged outdoor exertion.',
    'Monitor symptoms if you have respiratory conditions.',
  ],
  'Unhealthy for Sensitive Groups': [
    'Sensitive groups should limit outdoor exposure.',
    'Children and elderly should stay indoors.',
  ],
  'Unhealthy': [
    'Everyone should limit outdoor exposure.',
    'Wear N95/FFP2 mask outdoors.',
  ],
  'Very Unhealthy': [
    'Health alert — everyone may experience effects.',
    'Stay indoors with windows closed.',
  ],
  'Hazardous': [
    '⚠️ Emergency conditions — health alert.',
    'Stay indoors. Close all windows.',
    'Seek immediate medical help if symptomatic.',
  ],
}

function PollutantCard({ display_name, value, unit, sub_index }: {
  display_name: string; value: number; unit: string; sub_index?: number
}) {
  return (
    <div className="glass-card p-4">
      <div className="text-xs text-slate-500 mb-1">{display_name}</div>
      <div className="text-xl font-bold text-white">
        {value.toFixed(1)}
        <span className="text-xs text-slate-500 ml-1 font-normal">{unit}</span>
      </div>
      {sub_index != null && (
        <div className="text-xs text-slate-600 mt-0.5">Sub-index: {sub_index}</div>
      )}
    </div>
  )
}

function DashboardPage() {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const [location, setLocation] = useState<LocationState | null>(null)
  const [locationError, setLocationError] = useState<string | null>(null)
  const [gpsLoading, setGpsLoading] = useState(false)

  // Load saved locations to find primary
  const { data: savedLocations } = useQuery<LocationResponse[]>({
    queryKey: ['locations'],
    queryFn: async () => (await locationsApi.list()).data,
  })

  // Set location from primary saved location or GPS
  useEffect(() => {
    if (location) return
    const primary = savedLocations?.find(l => l.is_primary)
    if (primary) {
      setLocation({
        lat: primary.latitude,
        lon: primary.longitude,
        name: primary.display_name || primary.name,
        source: 'saved',
      })
    }
  }, [savedLocations, location])

  const requestGPS = useCallback(() => {
    if (!navigator.geolocation) {
      setLocationError('Geolocation is not supported by your browser')
      return
    }
    setGpsLoading(true)
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const { latitude, longitude } = pos.coords
        setGpsLoading(false)
        setLocationError(null)

        let locName = 'Current Location'
        let dispName = `GPS Location (${latitude.toFixed(2)}, ${longitude.toFixed(2)})`
        let city: string | undefined = undefined
        let state: string | undefined = undefined
        let country: string | undefined = undefined
        let countryCode: string | undefined = undefined

        try {
          const geoRes = await locationsApi.reverseGeocode(latitude, longitude)
          if (geoRes.data) {
            dispName = geoRes.data.display_name || dispName
            city = geoRes.data.city || undefined
            state = geoRes.data.state || undefined
            country = geoRes.data.country || undefined
            countryCode = geoRes.data.country_code || undefined
            locName = city || state || dispName.split(',')[0] || locName
          }
        } catch (e) {
          console.warn('Reverse geocode fallback:', e)
        }

        setLocation({
          lat: latitude,
          lon: longitude,
          name: locName,
          source: 'gps',
        })

        // Persist to database so Settings, Monitoring and server-side alerts have this location
        try {
          await locationsApi.create({
            name: locName,
            display_name: dispName,
            latitude,
            longitude,
            city,
            state,
            country,
            country_code: countryCode,
            is_current_location: true,
            is_primary: true,
          })
          queryClient.invalidateQueries({ queryKey: ['locations'] })
          queryClient.invalidateQueries({ queryKey: ['monitoring-status'] })
          queryClient.invalidateQueries({ queryKey: ['settings'] })
        } catch (e) {
          console.warn('Failed to persist GPS location to DB:', e)
        }
      },
      (err) => {
        setGpsLoading(false)
        if (err.code === 1) {
          setLocationError('Location permission denied. Please search for a location manually or save one in Settings.')
        } else if (err.code === 2) {
          setLocationError('Unable to determine your location. Please check GPS settings.')
        } else {
          setLocationError('Location request timed out. Please try again.')
        }
      },
      { timeout: 10000, maximumAge: 300000 }
    )
  }, [queryClient])

  // Auto-request GPS if no saved location
  useEffect(() => {
    if (!location && savedLocations?.length === 0) {
      requestGPS()
    }
  }, [savedLocations, location, requestGPS])

  // Current AQI query
  const {
    data: aqiResponse,
    isLoading: aqiLoading,
    error: aqiError,
    refetch: refetchAqi,
    dataUpdatedAt,
  } = useQuery<CurrentAQIResponse>({
    queryKey: ['air-quality-current', location?.lat, location?.lon],
    queryFn: async () => {
      if (!location) throw new Error('No location')
      return (await airQualityApi.getCurrent(location.lat, location.lon, location.name)).data
    },
    enabled: !!location,
    refetchInterval: 15 * 60 * 1000, // 15 minutes
    staleTime: 10 * 60 * 1000,
  })

  // Forecast query for 24h trend chart
  const { data: forecastData } = useQuery({
    queryKey: ['air-quality-forecast', location?.lat, location?.lon],
    queryFn: async () => {
      if (!location) throw new Error('No location')
      return (await airQualityApi.getForecast(location.lat, location.lon, 24)).data
    },
    enabled: !!location,
    staleTime: 30 * 60 * 1000,
  })

  // Monitoring status
  const { data: monitoringStatus } = useQuery({
    queryKey: ['monitoring-status'],
    queryFn: async () => (await monitoringApi.getStatus()).data,
    staleTime: 60 * 1000,
  })

  const aqi = aqiResponse?.data
  const category = aqi?.aqi_category
  const cat = aqi?.aqi_value != null ? getAQICategory(aqi.aqi_value, aqi.aqi_index_system) : null
  const healthAdvice = HEALTH_ADVICE[category || ''] || []

  // Build chart data from forecast
  const chartData = forecastData?.hourly?.slice(0, 24).map(h => ({
    time: format(new Date(h.time), 'HH:mm'),
    aqi: h.aqi_value,
  })) || []

  if (!location && !locationError && !gpsLoading) {
    return (
      <div className="p-6 flex flex-col items-center justify-center min-h-96">
        <MapPin className="w-12 h-12 text-slate-500 mb-4" />
        <h2 className="text-xl font-bold text-white mb-2">Set Your Location</h2>
        <p className="text-slate-400 text-center mb-6 max-w-sm">
          Allow location access or save a location in Settings to start monitoring.
        </p>
        <button onClick={requestGPS} className="btn-primary flex items-center gap-2">
          <MapPin className="w-4 h-4" />
          Use My Location
        </button>
      </div>
    )
  }

  return (
    <div className="p-4 md:p-6 max-w-7xl mx-auto space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">
            Good {new Date().getHours() < 12 ? 'Morning' : new Date().getHours() < 17 ? 'Afternoon' : 'Evening'},{' '}
            {user?.full_name.split(' ')[0]}! 🌿
          </h1>
          <div className="flex items-center gap-2 text-slate-400 text-sm mt-1">
            <MapPin className="w-3.5 h-3.5" />
            <span>{location?.name || 'Loading location…'}</span>
            {location?.source === 'gps' && (
              <span className="text-xs bg-brand-500/10 text-brand-400 px-2 py-0.5 rounded-full">GPS</span>
            )}
          </div>
        </div>
        <button
          onClick={() => { refetchAqi(); toast.success('Refreshing data…') }}
          disabled={aqiLoading}
          className="flex items-center gap-2 btn-secondary text-sm py-2 px-3"
          aria-label="Refresh air quality data"
        >
          <RefreshCw className={clsx('w-4 h-4', aqiLoading && 'animate-spin')} />
          <span className="hidden sm:inline">Refresh</span>
        </button>
      </div>

      {/* Location error */}
      {locationError && (
        <div className="flex items-start gap-3 p-4 bg-amber-500/10 border border-amber-500/20 rounded-xl" role="alert">
          <AlertTriangle className="w-4 h-4 text-amber-400 flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-amber-400 text-sm">{locationError}</p>
            <button onClick={requestGPS} className="text-xs text-amber-300 mt-1 hover:underline">
              Try again
            </button>
          </div>
        </div>
      )}

      {/* AQI data stale warning */}
      {aqiResponse?.status === 'stale' && (
        <div className="flex items-center gap-2 p-3 bg-amber-500/10 border border-amber-500/20 rounded-xl" role="alert">
          <Clock className="w-4 h-4 text-amber-400" />
          <span className="text-amber-400 text-sm">
            {aqiResponse.message || 'Showing cached data. Live data temporarily unavailable.'}
          </span>
        </div>
      )}

      {/* Unconfigured provider warning */}
      {aqiResponse?.status === 'unavailable' && (
        <div className="flex items-start gap-3 p-4 bg-red-500/10 border border-red-500/20 rounded-xl" role="alert">
          <AlertTriangle className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-red-400 text-sm font-medium">Air quality data unavailable</p>
            <p className="text-slate-400 text-xs mt-1">
              {aqiResponse.message || 'Configure an air quality API provider to see real data.'}
            </p>
          </div>
        </div>
      )}

      {(aqiLoading || gpsLoading || (!aqi && !aqiError && !!location)) ? (
        <DashboardSkeleton />
      ) : (
        <>
          {/* Main AQI card */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {/* AQI Gauge */}
            <div className="glass-card p-6 flex flex-col items-center md:col-span-1">
              <div className="text-sm font-medium text-slate-400 mb-4">
                {aqi?.aqi_index_system || 'Air Quality Index'}
              </div>
              <AQIGauge
                aqi={aqi?.aqi_value}
                system={aqi?.aqi_index_system}
                category={aqi?.aqi_category}
                size="lg"
              />
              {aqi && (
                <div className="mt-4 w-full space-y-1 text-xs text-slate-500">
                  <div className="flex items-center justify-between">
                    <span>Provider</span>
                    <span className="text-slate-400 capitalize">
                      {aqi.provider === 'open_meteo' ? 'Open-Meteo (Model)' : aqi.provider}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span>Measurement type</span>
                    <span className="text-slate-400 capitalize">{aqi.provider_measurement_type}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span>Measured at</span>
                    <span className="text-slate-400">
                      {format(new Date(aqi.measurement_time), 'HH:mm, dd MMM')}
                    </span>
                  </div>
                  {aqi.is_stale && (
                    <div className="flex items-center gap-1 text-amber-400 pt-1">
                      <Clock className="w-3 h-3" />
                      Stale — {formatDistanceToNow(new Date(aqi.retrieved_at))} old
                    </div>
                  )}
                  {aqi.is_cached && !aqi.is_stale && (
                    <div className="flex items-center gap-1 text-blue-400 pt-1">
                      <Info className="w-3 h-3" />
                      From cache — fresh
                    </div>
                  )}
                </div>
              )}
              {!aqi && !aqiLoading && (
                <div className="text-slate-500 text-sm text-center mt-4">
                  No data available
                </div>
              )}
            </div>

            {/* Pollutants */}
            <div className="md:col-span-2 space-y-4">
              <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider">
                Pollutant Levels
              </h2>
              {aqi?.pollutants && aqi.pollutants.length > 0 ? (
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  {aqi.pollutants.map(p => (
                    <PollutantCard key={p.pollutant} {...p} />
                  ))}
                </div>
              ) : (
                <div className="glass-card p-6 text-center text-slate-500 text-sm">
                  {aqiLoading ? 'Loading pollutant data…' : 'Pollutant data not available from this provider'}
                </div>
              )}

              {/* Health advisory */}
              {healthAdvice.length > 0 && (
                <div className="glass-card p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <Shield className="w-4 h-4 text-brand-400" />
                    <span className="text-sm font-semibold text-white">Health Advisory</span>
                    {category && <AQIBadge category={category} aqi={aqi?.aqi_value} system={aqi?.aqi_index_system} size="sm" />}
                  </div>
                  <ul className="space-y-1.5">
                    {healthAdvice.map((tip, i) => (
                      <li key={i} className="flex items-start gap-2 text-sm text-slate-300">
                        <span className="text-brand-500 mt-0.5 flex-shrink-0">•</span>
                        {tip}
                      </li>
                    ))}
                  </ul>
                  <p className="text-xs text-slate-600 mt-3">
                    Not medical advice. Consult a healthcare provider for personal health concerns.
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* 24h Forecast Trend */}
          <div className="glass-card p-6 min-w-0 overflow-hidden">
            <div className="flex items-center justify-between mb-6">
              <div className="flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-brand-400" />
                <h2 className="font-semibold text-white">24h AQI Forecast</h2>
              </div>
              {forecastData?.is_model_based && (
                <div className="flex items-center gap-1.5 text-xs text-amber-400/70 bg-amber-500/5 px-2.5 py-1 rounded-full border border-amber-500/10">
                  <Info className="w-3 h-3" />
                  Model-based forecast, not station observation
                </div>
              )}
            </div>
            {chartData.length > 0 ? (
              <ResponsiveContainer width="100%" height={200}>
                <AreaChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="aqiGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor={cat?.color || '#22c55e'} stopOpacity={0.3} />
                      <stop offset="95%" stopColor={cat?.color || '#22c55e'} stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                  <XAxis dataKey="time" tick={{ fill: '#64748b', fontSize: 11 }} tickLine={false} axisLine={false} />
                  <YAxis tick={{ fill: '#64748b', fontSize: 11 }} tickLine={false} axisLine={false} />
                  <Tooltip
                    contentStyle={{
                      background: '#1e293b',
                      border: '1px solid rgba(255,255,255,0.1)',
                      borderRadius: '8px',
                      color: '#e2e8f0',
                    }}
                    labelStyle={{ color: '#94a3b8' }}
                  />
                  <Area
                    type="monotone"
                    dataKey="aqi"
                    stroke={cat?.color || '#22c55e'}
                    strokeWidth={2}
                    fill="url(#aqiGrad)"
                    dot={false}
                    activeDot={{ r: 4, fill: cat?.color || '#22c55e' }}
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-48 flex items-center justify-center text-slate-500 text-sm">
                {location ? 'Forecast data loading…' : 'Set a location to see the forecast'}
              </div>
            )}
          </div>

          {/* Monitoring status */}
          {monitoringStatus && (
            <div className="glass-card p-5 flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className={clsx(
                  'w-8 h-8 rounded-lg flex items-center justify-center',
                  monitoringStatus.is_enabled
                    ? 'bg-brand-500/10'
                    : 'bg-white/5'
                )}>
                  <Activity className={clsx('w-4 h-4', monitoringStatus.is_enabled ? 'text-brand-400' : 'text-slate-500')} />
                </div>
                <div>
                  <p className="text-sm font-medium text-white">
                    Server-side Monitoring
                    <span className={clsx(
                      'ml-2 text-xs px-2 py-0.5 rounded-full',
                      monitoringStatus.is_enabled
                        ? 'bg-brand-500/10 text-brand-400'
                        : 'bg-white/5 text-slate-500'
                    )}>
                      {monitoringStatus.is_enabled ? 'Active' : 'Inactive'}
                    </span>
                  </p>
                  {monitoringStatus.last_check_at && (
                    <p className="text-xs text-slate-500 mt-0.5">
                      Last checked {formatDistanceToNow(new Date(monitoringStatus.last_check_at))} ago
                    </p>
                  )}
                </div>
              </div>
              <div className="text-right text-xs text-slate-500">
                <div>Threshold: AQI ≥ {monitoringStatus.aqi_threshold}</div>
                <div>Every {monitoringStatus.interval_minutes} min</div>
              </div>
            </div>
          )}
        </>
      )}

      {/* Provider data note */}
      {aqi && (
        <div className="text-xs text-slate-700 text-center pb-4">
          Data from {aqi.provider === 'open_meteo' ? 'Open-Meteo Air Quality API (model-based)' : `${aqi.provider} API`}
          {aqi.provider_measurement_type === 'modelled' && ' — model estimates, not direct station measurements'}
          . Last retrieved {formatDistanceToNow(new Date(aqi.retrieved_at))} ago.
        </div>
      )}
    </div>
  )
}

export default DashboardPage
export { DashboardPage }
