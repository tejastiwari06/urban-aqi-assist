import { useState, useEffect } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Search, Info, MapPin, Loader2, Plus, Check } from 'lucide-react'
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet'
import L from 'leaflet'
import { airQualityApi, locationsApi } from '../../services/api'
import { CurrentAQIResponse, LocationResponse, getAQICategory } from '../../types'
import toast from 'react-hot-toast'
import { format } from 'date-fns'

// Fix Leaflet default icon issue with bundlers
delete (L.Icon.Default.prototype as unknown as Record<string, unknown>)._getIconUrl
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
})

function createAQIIcon(aqi: number, system?: string) {
  const cat = getAQICategory(aqi, system)
  const color = cat.color
  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="46" height="46" viewBox="0 0 46 46">
      <circle cx="23" cy="23" r="21" fill="${color}" fill-opacity="0.25" stroke="${color}" stroke-width="2.5"/>
      <circle cx="23" cy="23" r="16" fill="#0f172a"/>
      <text x="23" y="28" text-anchor="middle" fill="#ffffff" font-size="12" font-weight="800" font-family="Inter,sans-serif">${aqi}</text>
    </svg>`
  return L.divIcon({
    html: svg,
    className: '',
    iconSize: [46, 46],
    iconAnchor: [23, 23],
    popupAnchor: [0, -24],
  })
}

function MapRecenter({ lat, lon, zoom }: { lat: number; lon: number; zoom?: number }) {
  const map = useMap()
  useEffect(() => {
    map.setView([lat, lon], zoom || map.getZoom())
  }, [lat, lon, zoom, map])
  return null
}

interface LocationAQI {
  location: LocationResponse
  aqi: CurrentAQIResponse | null
  loading: boolean
}

interface SearchedLocationItem {
  name: string
  display_name: string
  latitude: number
  longitude: number
  city?: string
  state?: string
  country?: string
}

export default function MapPage() {
  const queryClient = useQueryClient()
  const [searchQuery, setSearchQuery] = useState('')
  const [searching, setSearching] = useState(false)
  const [searchResults, setSearchResults] = useState<SearchedLocationItem[]>([])
  const [center, setCenter] = useState<[number, number]>([28.6139, 77.2090]) // Default Delhi
  const [mapZoom, setMapZoom] = useState(11)
  const [selectedLocation, setSelectedLocation] = useState<LocationResponse | null>(null)
  const [locationAQIs, setLocationAQIs] = useState<LocationAQI[]>([])
  
  // Currently active searched target
  const [activeSearch, setActiveSearch] = useState<{
    location: SearchedLocationItem
    aqi: CurrentAQIResponse | null
    loading: boolean
    saved: boolean
  } | null>(null)

  const { data: savedLocations = [] } = useQuery<LocationResponse[]>({
    queryKey: ['locations'],
    queryFn: async () => (await locationsApi.list()).data,
  })

  // Load AQI for each saved location
  useEffect(() => {
    if (!savedLocations.length) return
    const fetchAQIs = async () => {
      const results = await Promise.all(
        savedLocations.map(async (loc) => {
          try {
            const resp = await airQualityApi.getCurrent(loc.latitude, loc.longitude, loc.display_name || loc.name)
            return { location: loc, aqi: resp.data, loading: false }
          } catch {
            return { location: loc, aqi: null, loading: false }
          }
        })
      )
      setLocationAQIs(results)
    }
    fetchAQIs()
  }, [savedLocations])

  // Focus on primary location initially
  useEffect(() => {
    const primary = savedLocations.find(l => l.is_primary)
    if (primary) {
      setCenter([primary.latitude, primary.longitude])
      setMapZoom(12)
      setSelectedLocation(primary)
    } else if (savedLocations.length > 0) {
      setCenter([savedLocations[0].latitude, savedLocations[0].longitude])
      setMapZoom(11)
    }
  }, [savedLocations])

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!searchQuery.trim()) return
    setSearching(true)
    try {
      const res = await locationsApi.search(searchQuery.trim())
      const items: SearchedLocationItem[] = (res.data || []).map((r: any) => ({
        name: r.name,
        display_name: r.display_name,
        latitude: r.latitude,
        longitude: r.longitude,
        city: r.city,
        state: r.state,
        country: r.country,
      }))
      setSearchResults(items)
      if (items.length > 0) {
        selectSearchResult(items[0])
      } else {
        toast.error('No matching location found')
      }
    } catch (err) {
      toast.error('Failed to search locations')
    } finally {
      setSearching(false)
    }
  }

  const selectSearchResult = async (loc: SearchedLocationItem) => {
    setSearchResults([])
    setCenter([loc.latitude, loc.longitude])
    setMapZoom(13)
    setActiveSearch({
      location: loc,
      aqi: null,
      loading: true,
      saved: savedLocations.some(l => 
        Math.abs(l.latitude - loc.latitude) < 0.005 && Math.abs(l.longitude - loc.longitude) < 0.005
      ),
    })

    try {
      const aqiRes = await airQualityApi.getCurrent(loc.latitude, loc.longitude, loc.name)
      setActiveSearch(prev => prev ? { ...prev, aqi: aqiRes.data, loading: false } : null)
    } catch {
      setActiveSearch(prev => prev ? { ...prev, aqi: null, loading: false } : null)
      toast.error('Unable to fetch live AQI for this location')
    }
  }

  const handleSaveActiveSearch = async () => {
    if (!activeSearch) return
    try {
      await locationsApi.create({
        name: activeSearch.location.name,
        display_name: activeSearch.location.display_name,
        latitude: activeSearch.location.latitude,
        longitude: activeSearch.location.longitude,
        city: activeSearch.location.city,
        state: activeSearch.location.state,
        country: activeSearch.location.country,
        is_primary: savedLocations.length === 0,
      })
      queryClient.invalidateQueries({ queryKey: ['locations'] })
      queryClient.invalidateQueries({ queryKey: ['monitoring-status'] })
      setActiveSearch(prev => prev ? { ...prev, saved: true } : null)
      toast.success(`Saved ${activeSearch.location.name} to locations`)
    } catch {
      toast.error('Failed to save location')
    }
  }

  const AQI_LEGEND = [
    { label: 'Good (0–50)', color: '#00e400' },
    { label: 'Satisfactory (51–100)', color: '#a8e05f' },
    { label: 'Moderately Polluted (101–200)', color: '#ffff00' },
    { label: 'Poor (201–300)', color: '#ff7e00' },
    { label: 'Very Poor (301–400)', color: '#8f3f97' },
    { label: 'Severe (401–500)', color: '#7e0023' },
  ]

  return (
    <div className="flex flex-col h-full" style={{ minHeight: 'calc(100vh - 56px)' }}>
      {/* Header */}
      <div className="p-3 sm:p-4 md:p-6 pb-0">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 sm:gap-4 mb-3 sm:mb-4">
          <h1 className="text-lg sm:text-xl md:text-2xl font-bold text-white tracking-tight">Air Quality Map</h1>
          <div className="text-[11px] sm:text-xs text-slate-400 flex items-center gap-1.5">
            <Info className="w-3.5 h-3.5 text-brand-400 flex-shrink-0" />
            <span className="truncate">Interactive real-time map with live AQI feeds</span>
          </div>
        </div>

        {/* Search bar */}
        <div className="relative mb-3 sm:mb-4">
          <form onSubmit={handleSearch} className="flex gap-2">
            <div className="relative flex-1 min-w-0">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
              <input
                type="text"
                value={searchQuery}
                onChange={e => setSearchQuery(e.target.value)}
                placeholder="Search city, area or landmark (e.g. Rohini Delhi, Connaught Place)…"
                className="input-field pl-9 sm:pl-10 py-2 sm:py-2.5 text-xs sm:text-sm"
              />
            </div>
            <button type="submit" disabled={searching} className="btn-primary py-2 sm:py-2.5 px-3 sm:px-5 text-xs sm:text-sm flex items-center gap-1.5 flex-shrink-0">
              {searching ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
              <span className="hidden sm:inline">{searching ? 'Searching…' : 'Search'}</span>
            </button>
          </form>

          {/* Autocomplete / Results dropdown */}
          {searchResults.length > 0 && (
            <div className="absolute top-full left-0 right-0 mt-1 bg-navy-800 border border-white/10 rounded-xl shadow-2xl z-50 overflow-hidden">
              {searchResults.map((loc, idx) => (
                <button
                  key={idx}
                  onClick={() => selectSearchResult(loc)}
                  className="w-full text-left px-4 py-2.5 hover:bg-white/5 transition-colors border-b border-white/[0.04] last:border-0 flex items-center gap-3"
                >
                  <MapPin className="w-4 h-4 text-brand-400 shrink-0" />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-white truncate">{loc.name}</p>
                    <p className="text-xs text-slate-400 truncate">{loc.display_name}</p>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Map container */}
      <div className="flex-1 relative mx-2 sm:mx-4 mb-2 sm:mb-4 md:mx-6 md:mb-6 rounded-xl sm:rounded-2xl overflow-hidden border border-white/[0.08] min-h-[360px] sm:min-h-[460px] h-[calc(100vh-230px)]">
        <MapContainer
          center={center}
          zoom={mapZoom}
          style={{ height: '100%', width: '100%' }}
          className="z-0"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <MapRecenter lat={center[0]} lon={center[1]} zoom={mapZoom} />

          {/* Saved Locations Markers */}
          {locationAQIs.map(({ location, aqi }) => {
            const aqiValue = aqi?.data?.aqi_value
            const aqiSystem = aqi?.data?.aqi_index_system
            return (
              <Marker
                key={location.id}
                position={[location.latitude, location.longitude]}
                icon={aqiValue != null ? createAQIIcon(aqiValue, aqiSystem) : new L.Icon.Default()}
                eventHandlers={{ click: () => setSelectedLocation(location) }}
              >
                <Popup>
                  <div className="min-w-48 text-slate-900">
                    <p className="font-bold text-base mb-1">{location.display_name || location.name}</p>
                    {aqi?.data ? (
                      <>
                        <div className="text-2xl font-black" style={{ color: getAQICategory(aqi.data.aqi_value || 0, aqiSystem).color }}>
                          AQI {aqi.data.aqi_value ?? '—'}
                        </div>
                        <div className="text-sm font-semibold mb-1" style={{ color: getAQICategory(aqi.data.aqi_value || 0, aqiSystem).color }}>
                          {aqi.data.aqi_category}
                        </div>
                        <p className="text-xs text-slate-600">
                          {aqi.data.provider_measurement_type === 'modelled' ? 'Model estimate' : 'Station observation'} · {aqi.data.aqi_index_system}
                        </p>
                        <p className="text-xs text-slate-500">
                          {format(new Date(aqi.data.measurement_time), 'dd MMM HH:mm')}
                        </p>
                      </>
                    ) : (
                      <p className="text-sm text-slate-500">Data loading…</p>
                    )}
                  </div>
                </Popup>
              </Marker>
            )
          })}

          {/* Active Search Marker */}
          {activeSearch && (
            <Marker
              position={[activeSearch.location.latitude, activeSearch.location.longitude]}
              icon={
                activeSearch.aqi?.data?.aqi_value != null
                  ? createAQIIcon(activeSearch.aqi.data.aqi_value, activeSearch.aqi.data.aqi_index_system)
                  : new L.Icon.Default()
              }
            >
              <Popup autoPan>
                <div className="min-w-52 text-slate-900">
                  <span className="text-[10px] uppercase font-bold tracking-wider text-brand-600 bg-brand-50 px-2 py-0.5 rounded-full mb-1 inline-block">
                    Search Result
                  </span>
                  <p className="font-bold text-base mb-1">{activeSearch.location.name}</p>
                  {activeSearch.aqi?.data ? (
                    <>
                      <div className="text-3xl font-black" style={{ color: getAQICategory(activeSearch.aqi.data.aqi_value || 0).color }}>
                        AQI {activeSearch.aqi.data.aqi_value ?? '—'}
                      </div>
                      <div className="text-sm font-bold mb-2" style={{ color: getAQICategory(activeSearch.aqi.data.aqi_value || 0).color }}>
                        {activeSearch.aqi.data.aqi_category}
                      </div>
                      {!activeSearch.saved && (
                        <button
                          onClick={handleSaveActiveSearch}
                          className="w-full mt-2 py-1.5 px-3 bg-emerald-600 hover:bg-emerald-700 text-white font-medium rounded text-xs flex items-center justify-center gap-1.5"
                        >
                          <Plus className="w-3.5 h-3.5" />
                          Save this Location
                        </button>
                      )}
                    </>
                  ) : activeSearch.loading ? (
                    <p className="text-xs text-slate-500 flex items-center gap-1.5">
                      <Loader2 className="w-3 h-3 animate-spin" /> Fetching live air data…
                    </p>
                  ) : (
                    <p className="text-xs text-slate-500">Live data currently unavailable</p>
                  )}
                </div>
              </Popup>
            </Marker>
          )}
        </MapContainer>

        {/* AQI Legend overlay */}
        <div className="absolute bottom-2 sm:bottom-4 left-2 sm:left-4 bg-navy-900/90 backdrop-blur-sm border border-white/10 rounded-xl p-2 sm:p-3 z-[1000] max-w-[145px] sm:max-w-none shadow-xl">
          <p className="text-[10px] sm:text-xs font-semibold text-slate-300 mb-1.5">AQI Scale</p>
          <div className="grid grid-cols-2 sm:grid-cols-1 gap-x-2 gap-y-1">
            {AQI_LEGEND.map(({ label, color }) => (
              <div key={label} className="flex items-center gap-1.5">
                <div className="w-2 h-2 sm:w-2.5 sm:h-2.5 rounded-full flex-shrink-0" style={{ backgroundColor: color }} />
                <span className="text-[10px] sm:text-xs text-slate-400 truncate">{label}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Active Search Result Floating Panel */}
        {activeSearch && activeSearch.aqi?.data && (
          <div className="absolute top-2 sm:top-4 left-2 right-2 sm:right-auto sm:left-4 bg-navy-900/95 backdrop-blur-md border border-brand-500/30 rounded-xl sm:rounded-2xl p-3 sm:p-4 shadow-2xl z-[1000] max-w-sm animate-fade-in">
            <div className="flex items-start justify-between gap-3 mb-2">
              <div>
                <span className="text-[10px] uppercase font-bold text-brand-400 bg-brand-500/10 px-2 py-0.5 rounded-full">
                  Searched Location
                </span>
                <h3 className="font-bold text-white text-base mt-1">{activeSearch.location.name}</h3>
                <p className="text-xs text-slate-400 truncate max-w-[220px]">{activeSearch.location.display_name}</p>
              </div>
              <div className="text-right">
                <div className="text-3xl font-black" style={{ color: getAQICategory(activeSearch.aqi.data.aqi_value || 0).color }}>
                  {activeSearch.aqi.data.aqi_value}
                </div>
                <div className="text-xs font-semibold" style={{ color: getAQICategory(activeSearch.aqi.data.aqi_value || 0).color }}>
                  {activeSearch.aqi.data.aqi_category}
                </div>
              </div>
            </div>

            {/* Pollutants mini strip */}
            {activeSearch.aqi.data.pollutants && activeSearch.aqi.data.pollutants.length > 0 && (
              <div className="grid grid-cols-3 gap-2 my-3 p-2 bg-white/5 rounded-xl text-center text-xs">
                {activeSearch.aqi.data.pollutants.slice(0, 3).map(p => (
                  <div key={p.pollutant}>
                    <div className="text-slate-400 text-[10px]">{p.display_name}</div>
                    <div className="font-bold text-white">{p.value} <span className="text-[9px] font-normal text-slate-400">{p.unit}</span></div>
                  </div>
                ))}
              </div>
            )}

            {!activeSearch.saved ? (
              <button
                onClick={handleSaveActiveSearch}
                className="btn-primary w-full py-2 text-xs flex items-center justify-center gap-1.5"
              >
                <Plus className="w-3.5 h-3.5" /> Save Location
              </button>
            ) : (
              <div className="text-xs text-brand-400 flex items-center justify-center gap-1 py-1">
                <Check className="w-3.5 h-3.5" /> Saved in your locations
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
