import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { locationsApi, airQualityApi } from '../../services/api'
import { LocationResponse, CurrentAQIResponse, getAQICategory } from '../../types'
import { Heart, Wind, Eye, Shield, Home, Bike, AlertTriangle, Info, Leaf, MapPin, Loader2, Navigation } from 'lucide-react'
import { Skeleton } from '../../components/ui/Skeleton'
import AQIBadge from '../../components/ui/AQIBadge'
import toast from 'react-hot-toast'
import clsx from 'clsx'

interface AdviceSection {
  icon: typeof Heart
  title: string
  color: string
  items: string[]
}

function getHealthAdvice(aqi: number, category: string): AdviceSection[] {
  const catLower = (category || '').toLowerCase()
  const isHazardous = aqi > 300 || catLower.includes('hazardous') || catLower.includes('severe')
  const isVeryUnhealthy = (!isHazardous && (aqi > 200 || catLower.includes('very unhealthy') || catLower.includes('very poor')))
  const isUnhealthy = (!isHazardous && !isVeryUnhealthy && (aqi > 150 || catLower.includes('unhealthy') || catLower.includes('poor')))
  const isModerate = (!isHazardous && !isVeryUnhealthy && !isUnhealthy && (aqi > 100 || catLower.includes('moderate') || catLower.includes('sensitive')))
  const isSafe = !isHazardous && !isVeryUnhealthy && !isUnhealthy && !isModerate

  const severeColor = '#dc2626'
  const warnColor = '#f59e0b'
  const okColor = '#10b981'

  return [
    {
      icon: Bike,
      title: 'Outdoor Activities & Exercise',
      color: isSafe ? okColor : (isModerate ? warnColor : severeColor),
      items: isSafe
        ? [
          'Safe for all outdoor activities, workouts, and sports.',
          'Children, elderly, and active adults can exercise freely.',
          'Ideal conditions for outdoor runs and ventilation.',
        ]
        : isModerate
          ? [
            'Sensitive individuals (asthma, heart/lung conditions) should reduce prolonged outdoor exertion.',
            'General population can continue outdoor activities with scheduled rest periods.',
            'Avoid heavy exercise near high-traffic roadways.',
          ]
          : isUnhealthy
            ? [
              'Everyone should avoid prolonged or heavy outdoor physical exertion.',
              'Sensitive groups should stay indoors and reschedule outdoor events.',
              'Replace outdoor running with indoor treadmill or low-intensity workouts.',
            ]
            : isVeryUnhealthy
              ? [
                'Health Alert: Serious effects possible for the entire population.',
                'Avoid all outdoor physical activity; remain indoors.',
                'Children, pregnant individuals, and elderly must avoid going outdoors.',
              ]
              : [
                'Health Emergency: High danger of severe respiratory irritation.',
                'Do not step outside under any circumstances.',
                'All outdoor work and physical activities must be stopped.',
              ],
    },
    {
      icon: Shield,
      title: 'Respiratory & Mask Guidance',
      color: isSafe ? okColor : (isModerate ? warnColor : severeColor),
      items: isSafe
        ? [
          'No mask required for general population.',
          'Standard air quality is clear and uninhibited.',
        ]
        : isModerate
          ? [
            'Consider carrying an N95/FFP2 mask if commuting through heavy smog or traffic.',
            'Cloth or simple surgical masks offer limited protection against fine PM2.5 particulates.',
          ]
          : [
            'Certified N95, KN95, or FFP2 respirator mask is strongly recommended outdoors.',
            'Ensure airtight facial seal with no gaps around the nose and jawline.',
            'Replace disposable masks once damp or when breathing resistance increases.',
          ].concat(
            isHazardous ? ['Industrial P100 or elastomeric respirators advised for unavoidable outdoor exposure.'] : []
          ),
    },
    {
      icon: Home,
      title: 'Indoor Air Quality & Ventilation',
      color: isSafe ? okColor : (isModerate ? warnColor : severeColor),
      items: isSafe
        ? [
          'Open windows freely for natural ventilation and fresh airflow.',
          'Indoor air filtration is optional.',
        ]
        : isModerate
          ? [
            'Keep windows closed during morning rush hours and evening inversions.',
            'Run indoor air purifiers on auto/medium mode.',
          ]
          : [
            'Keep all windows and exterior doors tightly closed.',
            'Operate true HEPA air purifiers continuously in bedrooms and living rooms.',
            'Avoid burning candles, incense, or high-heat frying that generates indoor particulate smoke.',
          ].concat(
            isVeryUnhealthy || isHazardous
              ? ['Seal air gaps beneath exterior doors and window sills with draft stoppers.']
              : []
          ),
    },
    {
      icon: Heart,
      title: 'Sensitive & High-Risk Groups',
      color: isSafe ? okColor : severeColor,
      items: isSafe
        ? [
          'Low risk of air-pollution related respiratory symptoms.',
          'Asthma patients should continue standard maintenance medication.',
        ]
        : isModerate
          ? [
            'Asthma and COPD patients should keep quick-relief rescue inhalers on hand.',
            'Watch for coughing, wheezing, throat irritation, or unusual fatigue.',
          ]
          : isUnhealthy
            ? [
              'High health risk for people with heart disease, asthma, or lung illness.',
              'Remain indoors inside clean-air filtered rooms.',
              'Consult your physician if experiencing persistent shortness of breath.',
            ]
            : [
              'Severe health hazard: Seek immediate medical care if experiencing chest tightness or breathing distress.',
              'Do not hesitate to contact emergency medical services if symptoms escalate.',
            ],
    },
    {
      icon: Eye,
      title: 'Eye, Skin & Hydration',
      color: isSafe ? okColor : warnColor,
      items: isSafe
        ? ['No special eye or skin precautions necessary.']
        : [
          'Rinse eyes with clean lukewarm water or preservative-free saline drops if stinging occurs.',
          'Stay well-hydrated to keep mucous membranes moist and clear inhaled particulates.',
          'Wash face and hands thoroughly upon returning from outside.',
        ],
    },
  ]
}

export default function HealthPage() {
  const queryClient = useQueryClient()
  const [selectedLocationId, setSelectedLocationId] = useState<string | null>(null)
  const [gpsLoading, setGpsLoading] = useState(false)

  const { data: locations = [] } = useQuery<LocationResponse[]>({
    queryKey: ['locations'],
    queryFn: async () => (await locationsApi.list()).data,
  })

  // Selected or primary location
  const activeLoc = selectedLocationId
    ? locations.find(l => l.id === selectedLocationId) || locations[0]
    : locations.find(l => l.is_primary) || locations[0]

  const { data: aqiResp, isLoading } = useQuery<CurrentAQIResponse>({
    queryKey: ['air-quality-current', activeLoc?.latitude, activeLoc?.longitude],
    queryFn: async () => {
      if (!activeLoc) throw new Error('No location')
      return (await airQualityApi.getCurrent(activeLoc.latitude, activeLoc.longitude, activeLoc.name)).data
    },
    enabled: !!activeLoc,
    staleTime: 10 * 60 * 1000,
  })

  const requestGPS = () => {
    if (!navigator.geolocation) {
      toast.error('Geolocation is not supported by your browser')
      return
    }
    setGpsLoading(true)
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const { latitude, longitude } = pos.coords
        setGpsLoading(false)
        try {
          const geoRes = await locationsApi.reverseGeocode(latitude, longitude)
          const name = geoRes.data?.city || geoRes.data?.state || 'Current Location'
          await locationsApi.create({
            name,
            display_name: geoRes.data?.display_name || `${name} (${latitude.toFixed(2)}, ${longitude.toFixed(2)})`,
            latitude,
            longitude,
            city: geoRes.data?.city,
            state: geoRes.data?.state,
            country: geoRes.data?.country,
            is_current_location: true,
            is_primary: true,
          })
          queryClient.invalidateQueries({ queryKey: ['locations'] })
          toast.success(`Location set to ${name}`)
        } catch {
          toast.error('Failed to save GPS location')
        }
      },
      (err) => {
        setGpsLoading(false)
        toast.error('GPS error: ' + err.message)
      },
      { timeout: 10000, maximumAge: 300000 }
    )
  }

  const aqi = aqiResp?.data
  const aqiValue = aqi?.aqi_value
  const category = aqi?.aqi_category || 'Unknown'
  const adviceSections = aqiValue != null ? getHealthAdvice(aqiValue, category) : []
  const cat = aqiValue != null ? getAQICategory(aqiValue, aqi?.aqi_index_system) : null

  return (
    <div className="p-3 sm:p-4 md:p-6 max-w-4xl mx-auto space-y-4 sm:space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 sm:gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl md:text-3xl font-bold text-white flex items-center gap-2 tracking-tight">
            <Heart className="w-5 h-5 sm:w-6 sm:h-6 text-brand-400 flex-shrink-0" />
            <span>Health Advisor</span>
          </h1>
          <p className="text-slate-400 text-xs sm:text-sm mt-0.5 sm:mt-1">
            Clinical and environmental health precautions tailored to current air conditions
          </p>
        </div>

        {/* Location Selector */}
        {locations.length > 0 && (
          <div className="flex items-center gap-2 w-full sm:w-auto">
            <MapPin className="w-4 h-4 text-slate-400 flex-shrink-0" />
            <select
              value={activeLoc?.id || ''}
              onChange={e => setSelectedLocationId(e.target.value)}
              className="input-field text-xs sm:text-sm py-1.5 w-full sm:w-auto min-w-[150px]"
            >
              {locations.map(l => (
                <option key={l.id} value={l.id}>
                  {l.display_name || l.name} {l.is_primary ? '(Primary)' : ''}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Medical Disclaimer Banner */}
      <div className="flex items-start gap-2.5 p-3 sm:p-3.5 bg-amber-500/10 border border-amber-500/20 rounded-xl text-[11px] sm:text-xs text-amber-300">
        <AlertTriangle className="w-4 h-4 mt-0.5 flex-shrink-0 text-amber-400" />
        <span className="leading-relaxed">
          <strong>Medical Notice:</strong> Recommendations are synthesized from WHO, US-EPA, and CPCB environmental health guidelines for the general population. Individuals with chronic medical conditions should adhere to their personal medical treatment plan.
        </span>
      </div>

      {isLoading ? (
        <div className="space-y-4">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="glass-card p-5">
              <Skeleton className="h-5 w-32 mb-3" />
              <Skeleton className="h-3 w-full mb-2" />
              <Skeleton className="h-3 w-3/4" />
            </div>
          ))}
        </div>
      ) : !activeLoc ? (
        <div className="glass-card p-8 sm:p-12 text-center">
          <Leaf className="w-10 h-10 sm:w-12 sm:h-12 text-slate-600 mx-auto mb-4" />
          <h3 className="text-white font-semibold mb-2 text-base sm:text-lg">No Monitored Location Found</h3>
          <p className="text-slate-400 text-xs sm:text-sm mb-6 max-w-sm mx-auto">
            Enable location access or set a location in Settings to view personalized health guidance.
          </p>
          <button onClick={requestGPS} disabled={gpsLoading} className="btn-primary py-2 px-5 text-xs sm:text-sm inline-flex items-center gap-2">
            {gpsLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Navigation className="w-4 h-4" />}
            <span>{gpsLoading ? 'Detecting Location…' : 'Use My GPS Location'}</span>
          </button>
        </div>
      ) : (
        <>
          {/* Current AQI context banner */}
          <div className="glass-card p-4 sm:p-6 flex flex-col sm:flex-row items-center sm:items-start md:items-center gap-4 sm:gap-5">
            <div
              className="w-16 h-16 sm:w-20 sm:h-20 rounded-xl sm:rounded-2xl flex flex-col items-center justify-center text-2xl sm:text-3xl font-black border-2 shadow-inner shrink-0"
              style={{
                borderColor: cat?.color || '#888',
                color: cat?.color || 'white',
                backgroundColor: `${cat?.color || '#888'}15`,
              }}
            >
              <span>{aqiValue ?? '—'}</span>
              <span className="text-[9px] sm:text-[10px] font-semibold text-slate-400 tracking-wider">AQI</span>
            </div>
            <div className="text-center sm:text-left flex-1 min-w-0">
              <div className="flex items-center justify-center sm:justify-start gap-1.5 mb-1">
                <MapPin className="w-3.5 h-3.5 text-brand-400 flex-shrink-0" />
                <span className="text-xs sm:text-sm font-medium text-white truncate max-w-[260px] sm:max-w-none">{activeLoc.display_name || activeLoc.name}</span>
              </div>
              <h2 className="text-lg sm:text-xl font-bold" style={{ color: cat?.color || 'white' }}>
                {category}
              </h2>
              <p className="text-[11px] sm:text-xs text-slate-400 mt-0.5">
                Standard: {aqi?.aqi_index_system || 'US_EPA'} · {aqi?.provider_measurement_type === 'modelled' ? 'Model Forecast' : 'Station Observation'}
              </p>
            </div>
            {category && (
              <div className="shrink-0">
                <AQIBadge category={category} aqi={aqiValue} system={aqi?.aqi_index_system} size="md" />
              </div>
            )}
          </div>

          {/* Health advice sections */}
          {adviceSections.length > 0 ? (
            <div className="space-y-4">
              {adviceSections.map(({ icon: Icon, title, color, items }) => (
                <div key={title} className="glass-card p-5 border border-white/[0.06] hover:border-white/10 transition-colors">
                  <div className="flex items-center gap-2.5 mb-3.5">
                    <div className="w-8 h-8 rounded-lg flex items-center justify-center" style={{ backgroundColor: `${color}18` }}>
                      <Icon className="w-4 h-4" style={{ color }} />
                    </div>
                    <h3 className="font-semibold text-white text-base">{title}</h3>
                    <div
                      className="ml-auto w-2.5 h-2.5 rounded-full"
                      style={{ backgroundColor: color }}
                      aria-hidden="true"
                    />
                  </div>
                  <ul className="space-y-2.5">
                    {items.map((item, i) => (
                      <li key={i} className="flex items-start gap-2.5 text-sm text-slate-300">
                        <span className="mt-1.5 w-1.5 h-1.5 rounded-full flex-shrink-0" style={{ backgroundColor: color }} />
                        <span className="leading-relaxed">{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          ) : (
            <div className="glass-card p-8 text-center text-slate-400 text-sm">
              Health guidance will appear once air quality data is loaded for this location.
            </div>
          )}

          {/* General note */}
          <div className="text-xs text-slate-500 text-center pb-4 pt-2">
            Guidance synthesized from WHO, US-EPA, and CPCB environmental health guidelines.
          </div>
        </>
      )}
    </div>
  )
}
