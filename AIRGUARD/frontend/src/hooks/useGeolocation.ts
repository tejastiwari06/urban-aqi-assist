/**
 * useGeolocation — React hook for browser Geolocation API.
 *
 * Rules:
 * - Requests permission only once (cached after first grant/deny).
 * - Never hardcodes a default city.
 * - Provides honest error states for every failure scenario.
 * - Never calls GPS again after a permanent deny.
 */
import { useCallback, useEffect, useRef, useState } from 'react'

export interface GeolocationState {
  /** Current GPS coordinates, or null if unavailable */
  coordinates: { latitude: number; longitude: number } | null
  /** Whether the browser is currently fetching position */
  loading: boolean
  /** Human-readable error description, or null */
  error: string | null
  /** Whether the user has permanently denied location access */
  permissionDenied: boolean
  /** Trigger a fresh position lookup */
  refresh: () => void
}

const GEOLOCATION_OPTIONS: PositionOptions = {
  enableHighAccuracy: false,  // Faster battery-friendly lookup
  timeout: 10_000,            // 10 seconds
  maximumAge: 300_000,        // Accept cached position up to 5 min old
}

export function useGeolocation(): GeolocationState {
  const [coordinates, setCoordinates] = useState<{ latitude: number; longitude: number } | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [permissionDenied, setPermissionDenied] = useState(false)
  const watchIdRef = useRef<number | null>(null)

  const clearWatch = useCallback(() => {
    if (watchIdRef.current !== null) {
      navigator.geolocation.clearWatch(watchIdRef.current)
      watchIdRef.current = null
    }
  }, [])

  const onSuccess = useCallback((position: GeolocationPosition) => {
    setCoordinates({
      latitude: position.coords.latitude,
      longitude: position.coords.longitude,
    })
    setLoading(false)
    setError(null)
  }, [])

  const onError = useCallback((err: GeolocationPositionError) => {
    setLoading(false)
    clearWatch()

    switch (err.code) {
      case GeolocationPositionError.PERMISSION_DENIED:
        setPermissionDenied(true)
        setError(
          'Location access was denied. Enable location permissions in your browser settings, or use manual location search.'
        )
        break
      case GeolocationPositionError.POSITION_UNAVAILABLE:
        setError(
          'Your location could not be determined. GPS signal may be unavailable. Try manual location search.'
        )
        break
      case GeolocationPositionError.TIMEOUT:
        setError(
          'Location request timed out. Please check your connection or use manual location search.'
        )
        break
      default:
        setError('An unknown location error occurred. Please use manual location search.')
    }
  }, [clearWatch])

  const requestLocation = useCallback(() => {
    if (!navigator.geolocation) {
      setError('Geolocation is not supported by your browser. Please use manual location search.')
      return
    }
    if (permissionDenied) {
      // Don't re-request after permanent deny
      return
    }

    setLoading(true)
    setError(null)

    // Use getCurrentPosition for a one-time lookup
    // (watchPosition would be better for navigation apps but drains battery)
    navigator.geolocation.getCurrentPosition(onSuccess, onError, GEOLOCATION_OPTIONS)
  }, [onSuccess, onError, permissionDenied])

  // Auto-request on mount
  useEffect(() => {
    requestLocation()
    return clearWatch
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  return {
    coordinates,
    loading,
    error,
    permissionDenied,
    refresh: requestLocation,
  }
}
