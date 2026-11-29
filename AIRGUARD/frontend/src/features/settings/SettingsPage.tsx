import { useState, useEffect } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Settings, User, Bell, Shield, MapPin, Trash2, Save,
  CheckCircle, AlertTriangle, XCircle, Info, Moon, Sun,
  Eye, EyeOff, Loader2, Plus, ChevronDown, Navigation,
} from 'lucide-react'
import { settingsApi, monitoringApi, locationsApi } from '../../services/api'
import { useAuth } from '../../app/AuthContext'
import { LocationResponse } from '../../types'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import toast from 'react-hot-toast'
import clsx from 'clsx'
import { useNavigate } from 'react-router-dom'

const profileSchema = z.object({ full_name: z.string().min(2).max(255) })
type ProfileForm = z.infer<typeof profileSchema>

const AQI_THRESHOLDS = [
  { value: 51, label: 'Satisfactory (AQI ≥ 51)' },
  { value: 101, label: 'Moderately Polluted (AQI ≥ 101)' },
  { value: 201, label: 'Poor (AQI ≥ 201)' },
  { value: 301, label: 'Very Poor (AQI ≥ 301)' },
  { value: 401, label: 'Severe (AQI ≥ 401)' },
]

const INTERVALS = [
  { value: 60, label: 'Every 60 minutes (Hourly Report - Recommended)' },
  { value: 30, label: 'Every 30 minutes' },
  { value: 15, label: 'Every 15 minutes' },
  { value: 120, label: 'Every 2 hours' },
]

function StatusBadge({ ok, label }: { ok: boolean; label: string }) {
  return (
    <span className={clsx(
      'inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full',
      ok ? 'bg-brand-500/10 text-brand-400 border border-brand-500/20'
         : 'bg-red-500/10 text-red-400 border border-red-500/20'
    )}>
      {ok ? <CheckCircle className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
      {label}
    </span>
  )
}

export default function SettingsPage() {
  const { user, refreshUser, logout } = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [deletingAccount, setDeletingAccount] = useState(false)
  const [savingMonitoring, setSavingMonitoring] = useState(false)

  // Settings query
  const { data: settings, isLoading: settingsLoading, refetch: refetchSettings } = useQuery({
    queryKey: ['settings'],
    queryFn: async () => (await settingsApi.get()).data,
  })

  // Locations
  const { data: locations = [], refetch: refetchLocations } = useQuery<LocationResponse[]>({
    queryKey: ['locations'],
    queryFn: async () => (await locationsApi.list()).data,
  })

  // Profile form
  const { register: profileReg, handleSubmit: handleProfileSubmit, formState: { isSubmitting: profileSaving } } = useForm<ProfileForm>({
    resolver: zodResolver(profileSchema),
    values: { full_name: user?.full_name || '' },
  })

  // Monitoring local state
  const monitoring = settings?.monitoring
  const [monPref, setMonPref] = useState({
    is_enabled: true,
    aqi_threshold: 101,
    notify_email: true,
    notify_sms: false,
    interval_minutes: 60,
    monitoring_location_id: '',
    cooldown_minutes: 60,
    quiet_hours_start: '',
    quiet_hours_end: '',
  })

  // Synchronize state when settings load
  useEffect(() => {
    if (monitoring) {
      setMonPref({
        is_enabled: monitoring.is_enabled ?? true,
        aqi_threshold: monitoring.aqi_threshold ?? 101,
        notify_email: monitoring.notify_email ?? true,
        notify_sms: false,
        interval_minutes: monitoring.interval_minutes ?? 60,
        monitoring_location_id: monitoring.monitoring_location?.id ?? '',
        cooldown_minutes: monitoring.cooldown_minutes ?? 60,
        quiet_hours_start: monitoring.quiet_hours_start ?? '',
        quiet_hours_end: monitoring.quiet_hours_end ?? '',
      })
    }
  }, [monitoring])

  const saveProfile = async (data: ProfileForm) => {
    try {
      await settingsApi.updateProfile(data)
      await refreshUser()
      toast.success('Profile updated')
    } catch {
      toast.error('Failed to save profile')
    }
  }

  const saveMonitoring = async () => {
    setSavingMonitoring(true)
    try {
      await monitoringApi.updatePreferences({
        is_enabled: monPref.is_enabled,
        aqi_threshold: monPref.aqi_threshold,
        notify_email: monPref.notify_email,
        notify_sms: monPref.notify_sms,
        interval_minutes: monPref.interval_minutes,
        monitoring_location_id: monPref.monitoring_location_id || undefined,
        cooldown_minutes: monPref.cooldown_minutes,
        quiet_hours_start: monPref.quiet_hours_start || undefined,
        quiet_hours_end: monPref.quiet_hours_end || undefined,
      })
      await refetchSettings()
      queryClient.invalidateQueries({ queryKey: ['monitoring-status'] })
      toast.success('Monitoring preferences saved')
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Save failed'
      toast.error(msg)
    } finally {
      setSavingMonitoring(false)
    }
  }

  const deleteLocation = async (id: string) => {
    try {
      await locationsApi.delete(id)
      await refetchLocations()
      queryClient.invalidateQueries({ queryKey: ['locations'] })
      toast.success('Location removed')
    } catch {
      toast.error('Failed to delete location')
    }
  }

  const [gpsLoading, setGpsLoading] = useState(false)

  const handleUseGPSLocation = () => {
    if (!navigator.geolocation) {
      toast.error('Geolocation is not supported by your browser')
      return
    }
    setGpsLoading(true)
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const { latitude, longitude } = pos.coords
        setGpsLoading(false)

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

        try {
          const newLoc = await locationsApi.create({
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
          await refetchLocations()
          queryClient.invalidateQueries({ queryKey: ['locations'] })
          queryClient.invalidateQueries({ queryKey: ['monitoring-status'] })
          setMonPref(p => ({ ...p, monitoring_location_id: newLoc.data.id }))
          toast.success(`Location set to ${locName}`)
        } catch {
          toast.error('Failed to save GPS location')
        }
      },
      (err) => {
        setGpsLoading(false)
        toast.error('Unable to retrieve GPS location: ' + err.message)
      },
      { timeout: 10000, maximumAge: 300000 }
    )
  }

  const handleDeleteAccount = async () => {
    if (!confirm('Are you sure you want to permanently delete your account? All your data will be removed. This cannot be undone.')) return
    setDeletingAccount(true)
    try {
      await settingsApi.deleteAccount()
      await logout()
      toast.success('Account deleted')
      navigate('/')
    } catch {
      toast.error('Failed to delete account')
      setDeletingAccount(false)
    }
  }

  if (settingsLoading) {
    return (
      <div className="p-6 flex items-center justify-center min-h-96">
        <Loader2 className="w-8 h-8 text-brand-400 animate-spin" />
      </div>
    )
  }

  return (
    <div className="p-3 sm:p-4 md:p-6 max-w-3xl mx-auto space-y-6 sm:space-y-8 animate-fade-in">
      {/* Header */}
      <div>
        <h1 className="text-xl sm:text-2xl font-bold text-white flex items-center gap-2">
          <Settings className="w-5 h-5 sm:w-6 sm:h-6 text-brand-400" />
          Settings
        </h1>
        <p className="text-slate-400 text-xs sm:text-sm mt-1">Manage your account and notification preferences</p>
      </div>

      {/* Provider status */}
      <div className="glass-card p-4 sm:p-5">
        <h2 className="text-sm sm:text-base font-semibold text-white mb-3 sm:mb-4 flex items-center gap-2">
          <Info className="w-4 h-4 text-brand-400" />
          Provider Configuration Status
        </h2>
        <div className="flex flex-wrap gap-2 sm:gap-3">
          <StatusBadge ok={settings?.email_configured} label="Email Provider" />
          <StatusBadge ok={settings?.sms_configured} label="SMS Provider" />
          <StatusBadge ok={settings?.google_air_quality_configured} label="Google Air Quality API" />
        </div>
        {(!settings?.email_configured || !settings?.sms_configured || !settings?.google_air_quality_configured) && (
          <p className="text-xs text-slate-500 mt-3 leading-relaxed">
            Unconfigured providers require server-side environment variables.
            See deployment documentation for setup instructions.
          </p>
        )}
      </div>

      {/* Profile */}
      <div className="glass-card p-4 sm:p-5">
        <h2 className="text-sm sm:text-base font-semibold text-white mb-3 sm:mb-4 flex items-center gap-2">
          <User className="w-4 h-4 text-brand-400" />
          Profile
        </h2>
        <form onSubmit={handleProfileSubmit(saveProfile)} className="space-y-4">
          <div>
            <label className="input-label">Full name</label>
            <input type="text" className="input-field" {...profileReg('full_name')} />
          </div>
          <div>
            <label className="input-label">Email address</label>
            <div className="flex items-center gap-2">
              <input type="email" className="input-field truncate" value={user?.email || ''} readOnly disabled />
              {user?.is_email_verified
                ? <span title="Verified"><CheckCircle className="w-5 h-5 text-brand-400 flex-shrink-0" /></span>
                : <span title="Unverified"><XCircle className="w-5 h-5 text-red-400 flex-shrink-0" /></span>}
            </div>
          </div>
          <div>
            <label className="input-label">Mobile number</label>
            <div className="flex items-center gap-2">
              <input type="tel" className="input-field truncate" value={user?.phone || 'Not set'} readOnly disabled />
              {user?.is_phone_verified
                ? <span title="Verified"><CheckCircle className="w-5 h-5 text-brand-400 flex-shrink-0" /></span>
                : <span title="Unverified"><XCircle className="w-5 h-5 text-red-400 flex-shrink-0" /></span>}
            </div>
          </div>
          <button type="submit" disabled={profileSaving} className="btn-primary w-full sm:w-auto py-2.5 px-6 text-sm flex items-center justify-center gap-2">
            {profileSaving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
            Save Profile
          </button>
        </form>
      </div>

      {/* Saved Locations */}
      <div className="glass-card p-4 sm:p-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 mb-4">
          <h2 className="text-sm sm:text-base font-semibold text-white flex items-center gap-2">
            <MapPin className="w-4 h-4 text-brand-400" />
            Saved Locations
          </h2>
          <button
            onClick={handleUseGPSLocation}
            disabled={gpsLoading}
            className="btn-secondary text-xs py-1.5 px-3 flex items-center justify-center gap-1.5 self-start sm:self-auto"
          >
            {gpsLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Navigation className="w-3.5 h-3.5 text-brand-400" />}
            {gpsLoading ? 'Detecting GPS…' : 'Use Current GPS'}
          </button>
        </div>
        {locations.length === 0 ? (
          <p className="text-slate-500 text-xs sm:text-sm leading-relaxed">
            No saved locations. Grant GPS permission on the dashboard or the system will use your GPS coordinates.
          </p>
        ) : (
          <div className="space-y-2">
            {locations.map(loc => (
              <div key={loc.id} className="flex items-center justify-between gap-3 p-2.5 sm:p-3 bg-white/5 rounded-xl">
                <div className="flex items-center gap-2 min-w-0">
                  <MapPin className="w-4 h-4 text-slate-500 flex-shrink-0" />
                  <div className="min-w-0">
                    <p className="text-xs sm:text-sm font-medium text-white truncate">{loc.display_name || loc.name}</p>
                    <p className="text-[11px] sm:text-xs text-slate-500 truncate">
                      {loc.latitude.toFixed(4)}, {loc.longitude.toFixed(4)}
                      {loc.is_primary && ' · Primary'}
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => deleteLocation(loc.id)}
                  className="text-slate-500 hover:text-red-400 transition-colors p-1.5 flex-shrink-0"
                  aria-label={`Remove ${loc.name}`}
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Monitoring preferences */}
      <div className="glass-card p-4 sm:p-5">
        <h2 className="text-sm sm:text-base font-semibold text-white mb-4 flex items-center gap-2">
          <Bell className="w-4 h-4 text-brand-400" />
          Monitoring & Alerts
        </h2>

        <div className="space-y-4 sm:space-y-5">
          {/* Enable/disable toggle */}
          <div className="flex items-start sm:items-center justify-between gap-4">
            <div>
              <p className="text-sm font-medium text-white">Server-side Monitoring</p>
              <p className="text-xs text-slate-500 mt-0.5 leading-relaxed">
                Checks air quality on a schedule and sends alerts. Runs even when you're not in the app.
              </p>
            </div>
            <button
              onClick={() => setMonPref(p => ({ ...p, is_enabled: !p.is_enabled }))}
              className={clsx(
                'relative w-12 h-6 flex-shrink-0 rounded-full transition-colors focus:ring-2 focus:ring-brand-500 focus:ring-offset-2 focus:ring-offset-navy-900',
                monPref.is_enabled ? 'bg-brand-500' : 'bg-white/10'
              )}
              role="switch"
              aria-checked={monPref.is_enabled}
              aria-label="Enable server-side monitoring"
            >
              <span className={clsx(
                'absolute top-1 w-4 h-4 bg-white rounded-full transition-transform',
                monPref.is_enabled ? 'translate-x-7' : 'translate-x-1'
              )} />
            </button>
          </div>

          {/* Monitoring location */}
          <div>
            <label className="input-label">Monitoring Location</label>
            <select
              value={monPref.monitoring_location_id}
              onChange={e => setMonPref(p => ({ ...p, monitoring_location_id: e.target.value }))}
              className="input-field"
            >
              <option value="">Select a saved location</option>
              {locations.map(l => (
                <option key={l.id} value={l.id}>{l.display_name || l.name}</option>
              ))}
            </select>
            {locations.length === 0 && (
              <p className="text-xs text-amber-400 mt-1">
                No saved locations. The dashboard will auto-save your GPS location.
              </p>
            )}
          </div>

          {/* AQI threshold */}
          <div>
            <label className="input-label">Alert Threshold</label>
            <select
              value={monPref.aqi_threshold}
              onChange={e => setMonPref(p => ({ ...p, aqi_threshold: Number(e.target.value) }))}
              className="input-field"
            >
              {AQI_THRESHOLDS.map(t => (
                <option key={t.value} value={t.value}>{t.label}</option>
              ))}
            </select>
            <p className="text-xs text-slate-600 mt-1">
              You'll be alerted when AQI first crosses this threshold.
            </p>
          </div>

          {/* Monitoring interval */}
          <div>
            <label className="input-label">Monitoring Frequency</label>
            <select
              value={monPref.interval_minutes}
              onChange={e => setMonPref(p => ({ ...p, interval_minutes: Number(e.target.value) }))}
              className="input-field"
            >
              {INTERVALS.map(i => (
                <option key={i.value} value={i.value}>{i.label}</option>
              ))}
            </select>
          </div>

          {/* Channels */}
          <div>
            <label className="input-label">Notification Channels</label>
            <div className="space-y-3">
              <label className="flex items-start sm:items-center justify-between gap-3 p-3 bg-white/5 rounded-xl cursor-pointer group">
                <div className="flex items-start sm:items-center gap-3">
                  <div className="w-8 h-8 bg-blue-500/10 rounded-lg flex items-center justify-center flex-shrink-0 mt-0.5 sm:mt-0">
                    <Bell className="w-4 h-4 text-blue-400" />
                  </div>
                  <div>
                    <p className="text-xs sm:text-sm font-medium text-white">Email Alerts & Reports</p>
                    <p className="text-[11px] sm:text-xs text-slate-500 leading-relaxed">
                      {settings?.email_configured ? 'SMTP Active (Gmail delivery configured)' : '⚠️ Email provider not configured'}
                    </p>
                  </div>
                </div>
                <input
                  type="checkbox"
                  checked={monPref.notify_email}
                  onChange={e => setMonPref(p => ({ ...p, notify_email: e.target.checked }))}
                  className="accent-brand-500 w-4 h-4 flex-shrink-0 mt-1 sm:mt-0"
                  disabled={!settings?.email_configured}
                />
              </label>
            </div>
          </div>

          {/* Quiet hours */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 sm:gap-4">
            <div>
              <label className="input-label">Quiet Hours Start</label>
              <input
                type="time"
                value={monPref.quiet_hours_start}
                onChange={e => setMonPref(p => ({ ...p, quiet_hours_start: e.target.value }))}
                className="input-field"
              />
            </div>
            <div>
              <label className="input-label">Quiet Hours End</label>
              <input
                type="time"
                value={monPref.quiet_hours_end}
                onChange={e => setMonPref(p => ({ ...p, quiet_hours_end: e.target.value }))}
                className="input-field"
              />
            </div>
          </div>
          <p className="text-xs text-slate-600 -mt-2">
            No alerts will be sent during quiet hours.
          </p>

          {/* Save button */}
          <button
            onClick={saveMonitoring}
            disabled={savingMonitoring}
            className="btn-primary w-full sm:w-auto py-2.5 px-6 text-sm flex items-center justify-center gap-2"
          >
            {savingMonitoring ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
            Save Changes
          </button>
        </div>
      </div>

      {/* Account security */}
      <div className="glass-card p-4 sm:p-5">
        <h2 className="text-sm sm:text-base font-semibold text-white mb-4 flex items-center gap-2">
          <Shield className="w-4 h-4 text-brand-400" />
          Account & Security
        </h2>
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-3 p-3 bg-white/5 rounded-xl">
            <div>
              <p className="text-xs sm:text-sm font-medium text-white">Password</p>
              <p className="text-[11px] sm:text-xs text-slate-500">Change your login password</p>
            </div>
            <button className="btn-secondary text-xs py-1.5 px-3 flex-shrink-0">Change</button>
          </div>
          <div className="p-3.5 sm:p-4 bg-red-500/5 border border-red-500/10 rounded-xl">
            <p className="text-xs sm:text-sm font-medium text-red-400 mb-1">Danger Zone</p>
            <p className="text-[11px] sm:text-xs text-slate-500 mb-3 leading-relaxed">
              Permanently delete your account and all associated data. This action cannot be undone.
            </p>
            <button
              onClick={handleDeleteAccount}
              disabled={deletingAccount}
              className="btn-danger w-full sm:w-auto text-xs sm:text-sm py-2 px-4 flex items-center justify-center gap-2"
            >
              {deletingAccount ? <Loader2 className="w-4 h-4 animate-spin" /> : <Trash2 className="w-4 h-4" />}
              Delete Account
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
