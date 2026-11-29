/**
 * AnalyticsPage — Historical AQI trends and pollutant analysis.
 *
 * Rules:
 * - Charts only display real data from the backend.
 * - Empty state shown when no historical data exists.
 * - Date range selector requests real data, not generated ranges.
 * - All chart values labeled with provider and index system.
 */
import { useState, useEffect, useCallback } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  AreaChart,
  Area,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts'
import { BarChart2, TrendingUp, TrendingDown, Minus, AlertCircle, Info } from 'lucide-react'
import { locationsApi, airQualityApi } from '@/services/api'
import type { SavedLocation, AQIHistory } from '@/types'
import { getAQICategory } from '@/types'
import { Skeleton } from '@/components/ui/Skeleton'
import AQIBadge from '@/components/ui/AQIBadge'

type TimeRange = '24h' | '7d' | '30d'

const TIME_RANGE_LABELS: Record<TimeRange, string> = {
  '24h': 'Last 24 Hours',
  '7d': 'Last 7 Days',
  '30d': 'Last 30 Days',
}

const TIME_RANGE_HOURS: Record<TimeRange, number> = {
  '24h': 24,
  '7d': 168,
  '30d': 720,
}

function formatTimeLabel(isoString: string, range: TimeRange): string {
  const date = new Date(isoString)
  if (range === '24h') {
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }
  return date.toLocaleDateString([], { month: 'short', day: 'numeric' })
}

interface StatsCardProps {
  label: string
  value: string | number | null
  unit?: string
  trend?: 'up' | 'down' | 'flat' | null
  loading?: boolean
}

function StatsCard({ label, value, unit, trend, loading }: StatsCardProps) {
  if (loading) return <Skeleton className="h-24 rounded-xl" />

  const TrendIcon = trend === 'up' ? TrendingUp : trend === 'down' ? TrendingDown : Minus
  const trendColor = trend === 'up' ? 'text-red-400' : trend === 'down' ? 'text-green-400' : 'text-slate-400'

  return (
    <div className="glass-card rounded-xl p-4">
      <p className="text-xs text-slate-400 mb-1">{label}</p>
      <div className="flex items-end gap-2">
        <span className="text-2xl font-bold text-white">
          {value ?? '—'}
        </span>
        {unit && value !== null && (
          <span className="text-sm text-slate-400 mb-0.5">{unit}</span>
        )}
        {trend && value !== null && (
          <TrendIcon className={`h-4 w-4 mb-0.5 ${trendColor}`} />
        )}
      </div>
    </div>
  )
}

function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center py-20 text-center">
      <BarChart2 className="h-12 w-12 text-slate-600 mb-4" />
      <h3 className="text-lg font-medium text-slate-300 mb-2">No historical data yet</h3>
      <p className="text-sm text-slate-500 max-w-sm">
        Historical data will appear here once monitoring has been active for the selected time period.
        Enable monitoring in Settings to start collecting data.
      </p>
    </div>
  )
}

export default function AnalyticsPage() {
  const [selectedLocationId, setSelectedLocationId] = useState<string | null>(null)
  const [timeRange, setTimeRange] = useState<TimeRange>('24h')

  // Load saved locations
  const { data: locations, isLoading: locationsLoading } = useQuery<SavedLocation[]>({
    queryKey: ['locations'],
    queryFn: async () => (await locationsApi.list()).data,
  })

  // Set default location via useEffect (TanStack Query v5 — no onSuccess in useQuery)
  useEffect(() => {
    if (locations && locations.length > 0 && !selectedLocationId) {
      const primary = locations.find((l) => l.is_primary) ?? locations[0]
      setSelectedLocationId(primary.id)
    }
  }, [locations, selectedLocationId])

  const selectedLocation = locations?.find((l) => l.id === selectedLocationId)

  // Load historical data for selected location
  const {
    data: historyData,
    isLoading: historyLoading,
    isError: historyError,
    error: historyErr,
  } = useQuery<AQIHistory>({
    queryKey: ['history', selectedLocationId, timeRange],
    queryFn: async () => {
      if (!selectedLocation) throw new Error('No location selected')
      const resp = await airQualityApi.history(
        selectedLocation.latitude,
        selectedLocation.longitude,
        TIME_RANGE_HOURS[timeRange]
      )
      return resp.data
    },
    enabled: !!selectedLocation,
    staleTime: 10 * 60 * 1000, // 10 minutes
  })

  const rawList = (historyData as any)?.data || (historyData as any)?.readings || []
  const chartData = rawList.map((r: any) => {
    const rawTime = r.time || r.fetched_at || r.created_at
    return {
      time: rawTime ? formatTimeLabel(rawTime, timeRange) : '',
      rawTime,
      aqi: r.aqi_value,
      pm25: r.pm25 ?? r.pollutants?.find((p: any) => p.code === 'pm2_5' || p.pollutant === 'pm25')?.value ?? null,
      pm10: r.pm10 ?? r.pollutants?.find((p: any) => p.code === 'pm10' || p.pollutant === 'pm10')?.value ?? null,
      no2: r.no2 ?? r.pollutants?.find((p: any) => p.code === 'nitrogen_dioxide' || p.pollutant === 'no2')?.value ?? null,
      o3: r.o3 ?? r.pollutants?.find((p: any) => p.code === 'ozone' || p.pollutant === 'o3')?.value ?? null,
      category: r.aqi_category,
    }
  })

  // Calculate stats from real data only
  const aqiValues = chartData.map((d) => d.aqi).filter((v): v is number => v !== null)
  const avgAqi = aqiValues.length > 0 ? Math.round(aqiValues.reduce((a, b) => a + b, 0) / aqiValues.length) : null
  const maxAqi = aqiValues.length > 0 ? Math.max(...aqiValues) : null
  const minAqi = aqiValues.length > 0 ? Math.min(...aqiValues) : null

  const trend = useCallback((): 'up' | 'down' | 'flat' | null => {
    if (aqiValues.length < 4) return null
    const recent = aqiValues.slice(-Math.ceil(aqiValues.length / 3))
    const earlier = aqiValues.slice(0, Math.ceil(aqiValues.length / 3))
    const recentAvg = recent.reduce((a, b) => a + b, 0) / recent.length
    const earlierAvg = earlier.reduce((a, b) => a + b, 0) / earlier.length
    if (recentAvg > earlierAvg + 5) return 'up'
    if (recentAvg < earlierAvg - 5) return 'down'
    return 'flat'
  }, [aqiValues])

  const isLoading = locationsLoading || historyLoading
  const hasData = chartData.length > 0

  return (
    <div className="p-3 sm:p-4 md:p-6 space-y-4 sm:space-y-6 max-w-7xl mx-auto animate-fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 sm:gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl md:text-3xl font-bold text-white tracking-tight">Analytics & Trends</h1>
          <p className="text-slate-400 text-xs sm:text-sm mt-0.5 sm:mt-1">Historical air quality data from your monitoring locations</p>
        </div>

        {/* Controls */}
        <div className="flex flex-wrap items-center gap-2 sm:gap-3 w-full sm:w-auto">
          {/* Location selector */}
          {locations && locations.length > 0 && (
            <select
              value={selectedLocationId ?? ''}
              onChange={(e) => setSelectedLocationId(e.target.value || null)}
              className="input-field text-xs sm:text-sm py-1.5 sm:py-2 w-full sm:w-auto min-w-[140px]"
              aria-label="Select location"
            >
              {locations.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.name}
                </option>
              ))}
            </select>
          )}

          {/* Time range */}
          <div className="flex gap-1 glass-card rounded-xl p-1 overflow-x-auto max-w-full">
            {(Object.keys(TIME_RANGE_LABELS) as TimeRange[]).map((range) => (
              <button
                key={range}
                onClick={() => setTimeRange(range)}
                className={`px-2.5 sm:px-3 py-1 sm:py-1.5 rounded-lg text-xs sm:text-sm font-medium transition-all shrink-0 ${
                  timeRange === range
                    ? 'bg-brand-600 text-white shadow'
                    : 'text-slate-400 hover:text-white hover:bg-white/5'
                }`}
              >
                {range}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Provider notice */}
      {historyData?.provider && (
        <div className="flex items-start gap-2 glass-card rounded-xl px-3 sm:px-4 py-2.5 sm:py-3 text-xs text-slate-400">
          <Info className="h-4 w-4 text-brand-400 mt-0.5 shrink-0" />
          <p className="leading-relaxed">
            Data source: <span className="text-slate-200 font-medium">{historyData.provider}</span>
            {historyData.is_model_based && ' (model-based estimates)'}
            {' · '}
            <span className="text-slate-200 font-medium">{historyData.aqi_index ?? 'AQI'}</span> index
          </p>
        </div>
      )}

      {/* Stats cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5 sm:gap-4">
        <StatsCard
          label="Average AQI"
          value={avgAqi}
          loading={isLoading}
        />
        <StatsCard
          label="Peak AQI"
          value={maxAqi}
          loading={isLoading}
          trend={trend()}
        />
        <StatsCard
          label="Best AQI"
          value={minAqi}
          loading={isLoading}
        />
        <StatsCard
          label="Readings"
          value={isLoading ? null : aqiValues.length}
          loading={isLoading}
        />
      </div>

      {/* Error state */}
      {historyError && (
        <div className="flex items-start gap-3 glass-card rounded-xl p-4 border border-red-500/20">
          <AlertCircle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" />
          <div>
            <p className="text-sm font-medium text-red-400">Failed to load historical data</p>
            <p className="text-xs text-slate-500 mt-1">
              {historyErr instanceof Error ? historyErr.message : 'An unknown error occurred.'}
            </p>
          </div>
        </div>
      )}

      {/* Loading skeleton */}
      {isLoading && !historyError && (
        <div className="space-y-4">
          <Skeleton className="h-64 rounded-xl" />
          <Skeleton className="h-48 rounded-xl" />
        </div>
      )}

      {/* No data */}
      {!isLoading && !historyError && !hasData && <EmptyState />}

      {/* AQI Trend Chart */}
      {!isLoading && hasData && (
        <div className="glass-card rounded-xl sm:rounded-2xl p-3 sm:p-6 min-w-0 overflow-hidden">
          <h2 className="text-sm sm:text-base font-semibold text-white mb-1">AQI Trend — {TIME_RANGE_LABELS[timeRange]}</h2>
          {selectedLocation && (
            <p className="text-xs text-slate-400 mb-3 sm:mb-4 truncate">{selectedLocation.name}</p>
          )}
          <ResponsiveContainer width="100%" height={240}>
            <AreaChart data={chartData} margin={{ top: 5, right: 10, left: -25, bottom: 5 }}>
              <defs>
                <linearGradient id="aqiGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#22c55e" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#22c55e" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis
                dataKey="time"
                tick={{ fill: '#94a3b8', fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                interval="preserveStartEnd"
              />
              <YAxis
                tick={{ fill: '#94a3b8', fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                width={35}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: 'rgba(15,23,42,0.9)',
                  border: '1px solid rgba(255,255,255,0.1)',
                  borderRadius: '8px',
                  color: '#f1f5f9',
                  fontSize: 12,
                }}
                formatter={(value: number) => [value, 'AQI']}
              />
              <Area
                type="monotone"
                dataKey="aqi"
                stroke="#22c55e"
                strokeWidth={2}
                fill="url(#aqiGradient)"
                dot={false}
                activeDot={{ r: 4, fill: '#22c55e' }}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Pollutant Chart */}
      {!isLoading && hasData && (
        <div className="glass-card rounded-xl sm:rounded-2xl p-3 sm:p-6 min-w-0 overflow-hidden">
          <h2 className="text-sm sm:text-base font-semibold text-white mb-3 sm:mb-4">Pollutant Concentrations (µg/m³)</h2>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={chartData} margin={{ top: 5, right: 10, left: -25, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis
                dataKey="time"
                tick={{ fill: '#94a3b8', fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                interval="preserveStartEnd"
              />
              <YAxis
                tick={{ fill: '#94a3b8', fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                width={35}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: 'rgba(15,23,42,0.9)',
                  border: '1px solid rgba(255,255,255,0.1)',
                  borderRadius: '8px',
                  color: '#f1f5f9',
                  fontSize: 12,
                }}
              />
              <Legend wrapperStyle={{ fontSize: 12, color: '#94a3b8' }} />
              {chartData.some((d) => d.pm25 !== null) && (
                <Line type="monotone" dataKey="pm25" name="PM₂.₅" stroke="#f97316" strokeWidth={2} dot={false} />
              )}
              {chartData.some((d) => d.pm10 !== null) && (
                <Line type="monotone" dataKey="pm10" name="PM₁₀" stroke="#eab308" strokeWidth={2} dot={false} />
              )}
              {chartData.some((d) => d.no2 !== null) && (
                <Line type="monotone" dataKey="no2" name="NO₂" stroke="#8b5cf6" strokeWidth={2} dot={false} />
              )}
              {chartData.some((d) => d.o3 !== null) && (
                <Line type="monotone" dataKey="o3" name="O₃" stroke="#06b6d4" strokeWidth={2} dot={false} />
              )}
            </LineChart>
          </ResponsiveContainer>
          <p className="text-xs text-slate-500 mt-3">
            * Concentrations are model-based estimates. Values represent hourly averages.
          </p>
        </div>
      )}

      {/* No location configured */}
      {!locationsLoading && (!locations || locations.length === 0) && (
        <div className="flex flex-col items-center justify-center py-16 text-center glass-card rounded-xl">
          <MapPinIcon className="h-10 w-10 text-slate-600 mb-3" />
          <h3 className="text-base font-medium text-slate-300 mb-2">No locations saved</h3>
          <p className="text-sm text-slate-500">
            Save a location in Settings or the Dashboard to start tracking historical data.
          </p>
        </div>
      )}
    </div>
  )
}

export { AnalyticsPage }

// Inline icon to avoid extra import
function MapPinIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
        d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
        d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
    </svg>
  )
}
