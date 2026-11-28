/**
 * LocationSearch — Nominatim-powered location search component.
 *
 * Rules:
 * - Only queries Nominatim (OpenStreetMap) — free, no API key.
 * - Shows loading/error states honestly.
 * - Respects Nominatim's usage policy (no more than 1 req/sec).
 * - Never invents location results.
 */
import { useState, useRef, useCallback } from 'react'
import { Search, MapPin, Loader2, X } from 'lucide-react'

interface NominatimResult {
  place_id: number
  display_name: string
  lat: string
  lon: string
  address?: {
    city?: string
    town?: string
    village?: string
    state?: string
    country?: string
  }
}

export interface LocationResult {
  displayName: string
  latitude: number
  longitude: number
  shortName: string
}

interface LocationSearchProps {
  onLocationSelect: (location: LocationResult) => void
  placeholder?: string
  className?: string
}

const NOMINATIM_URL = 'https://nominatim.openstreetmap.org/search'
const DEBOUNCE_MS = 500

export function LocationSearch({
  onLocationSelect,
  placeholder = 'Search for a location...',
  className = '',
}: LocationSearchProps) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<NominatimResult[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showResults, setShowResults] = useState(false)
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  const search = useCallback(async (q: string) => {
    if (q.trim().length < 2) {
      setResults([])
      setShowResults(false)
      return
    }

    // Cancel previous request
    abortRef.current?.abort()
    abortRef.current = new AbortController()

    setLoading(true)
    setError(null)

    try {
      const params = new URLSearchParams({
        q: q.trim(),
        format: 'json',
        limit: '5',
        addressdetails: '1',
      })

      const resp = await fetch(`${NOMINATIM_URL}?${params}`, {
        signal: abortRef.current.signal,
        headers: {
          'Accept-Language': 'en',
          'User-Agent': 'AirGuard/1.0 (urban air quality app)',
        },
      })

      if (!resp.ok) {
        throw new Error(`Location search failed: ${resp.status}`)
      }

      const data: NominatimResult[] = await resp.json()
      setResults(data)
      setShowResults(true)
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') return
      setError('Location search failed. Please check your connection and try again.')
      setResults([])
    } finally {
      setLoading(false)
    }
  }, [])

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value
    setQuery(value)

    if (debounceRef.current) clearTimeout(debounceRef.current)
    debounceRef.current = setTimeout(() => search(value), DEBOUNCE_MS)
  }

  const handleSelect = (result: NominatimResult) => {
    const addr = result.address
    const shortName =
      addr?.city || addr?.town || addr?.village || result.display_name.split(',')[0]

    onLocationSelect({
      displayName: result.display_name,
      latitude: parseFloat(result.lat),
      longitude: parseFloat(result.lon),
      shortName,
    })

    setQuery(shortName)
    setShowResults(false)
    setResults([])
  }

  const handleClear = () => {
    setQuery('')
    setResults([])
    setShowResults(false)
    setError(null)
  }

  return (
    <div className={`relative ${className}`}>
      {/* Input */}
      <div className="relative flex items-center">
        <Search className="absolute left-3 h-4 w-4 text-slate-400 pointer-events-none" />
        <input
          type="text"
          value={query}
          onChange={handleInputChange}
          onFocus={() => results.length > 0 && setShowResults(true)}
          placeholder={placeholder}
          className="w-full input-field pl-9 pr-9"
          autoComplete="off"
          aria-label="Location search"
          aria-expanded={showResults}
          aria-controls="location-search-results"
          role="combobox"
        />
        {loading && (
          <Loader2 className="absolute right-3 h-4 w-4 text-brand-400 animate-spin" />
        )}
        {!loading && query && (
          <button
            onClick={handleClear}
            className="absolute right-3 text-slate-400 hover:text-slate-200 transition-colors"
            aria-label="Clear search"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* Error */}
      {error && (
        <p className="mt-1 text-xs text-red-400">{error}</p>
      )}

      {/* Results dropdown */}
      {showResults && results.length > 0 && (
        <ul
          id="location-search-results"
          role="listbox"
          className="absolute z-50 mt-1 w-full glass-card rounded-xl shadow-xl overflow-hidden"
        >
          {results.map((result) => (
            <li key={result.place_id} role="option">
              <button
                onClick={() => handleSelect(result)}
                className="w-full flex items-start gap-3 px-4 py-3 text-left hover:bg-white/5 transition-colors"
              >
                <MapPin className="h-4 w-4 text-brand-400 mt-0.5 shrink-0" />
                <span className="text-sm text-slate-200 line-clamp-2 leading-snug">
                  {result.display_name}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {showResults && results.length === 0 && !loading && query.length >= 2 && (
        <div className="absolute z-50 mt-1 w-full glass-card rounded-xl px-4 py-3">
          <p className="text-sm text-slate-400">No locations found for "{query}"</p>
        </div>
      )}
    </div>
  )
}
