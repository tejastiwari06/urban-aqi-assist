import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Bell, Mail, MessageSquare, AlertTriangle, Info, ChevronRight, Filter, Send } from 'lucide-react'
import { format, formatDistanceToNow } from 'date-fns'
import { alertsApi } from '../../services/api'
import { AlertEvent, AlertsListResponse, getAQICategory } from '../../types'
import { Skeleton } from '../../components/ui/Skeleton'
import AQIBadge from '../../components/ui/AQIBadge'
import clsx from 'clsx'
import toast from 'react-hot-toast'

function AlertCard({ alert }: { alert: AlertEvent }) {
  const cat = alert.aqi_value != null
    ? getAQICategory(alert.aqi_value, alert.aqi_index_system)
    : null

  const eventIcons: Record<string, JSX.Element> = {
    threshold_crossed: <AlertTriangle className="w-4 h-4 text-red-400" />,
    escalation: <AlertTriangle className="w-4 h-4 text-orange-400" />,
    improvement: <Info className="w-4 h-4 text-brand-400" />,
    test: <Info className="w-4 h-4 text-blue-400" />,
  }

  const eventLabels: Record<string, string> = {
    threshold_crossed: 'Threshold Crossed',
    escalation: 'Escalation',
    improvement: 'Air Quality Improved',
    test: 'Test Notification',
  }

  return (
    <div className={clsx(
      'glass-card p-5 border-l-4 hover:border-l-brand-500/50 transition-colors',
      alert.event_type === 'threshold_crossed' && 'border-l-red-500/50',
      alert.event_type === 'escalation' && 'border-l-orange-500/50',
      alert.event_type === 'improvement' && 'border-l-brand-500/50',
      alert.event_type === 'test' && 'border-l-blue-500/50',
    )}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-start gap-3 min-w-0">
          <div className="mt-0.5 flex-shrink-0">
            {eventIcons[alert.event_type] || <Bell className="w-4 h-4 text-slate-400" />}
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-semibold text-white text-sm">
                {eventLabels[alert.event_type] || alert.event_type}
              </span>
              {alert.aqi_value != null && (
                <AQIBadge
                  aqi={alert.aqi_value}
                  system={alert.aqi_index_system}
                  size="sm"
                />
              )}
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              {alert.location_name || 'Unknown location'}
            </p>
            {alert.aqi_value != null && (
              <p className="text-xs text-slate-400 mt-1">
                AQI: <span className="font-bold" style={{ color: cat?.color }}>{alert.aqi_value}</span>
                {alert.aqi_index_system && ` (${alert.aqi_index_system})`}
              </p>
            )}
          </div>
        </div>
        <div className="text-right flex-shrink-0">
          <p className="text-xs text-slate-500">
            {formatDistanceToNow(new Date(alert.created_at))} ago
          </p>
          <p className="text-xs text-slate-600 mt-0.5">
            {format(new Date(alert.created_at), 'dd MMM, HH:mm')}
          </p>
          {/* Notification channels */}
          <div className="flex items-center gap-1.5 mt-2 justify-end">
            {alert.channels_notified.includes('email') && (
              <div className="flex items-center gap-1 bg-emerald-500/10 text-emerald-400 text-xs px-2.5 py-0.5 rounded-full border border-emerald-500/20 font-medium">
                <Mail className="w-3 h-3" />
                Email Delivered
              </div>
            )}
            {alert.channels_notified.length === 0 && (
              <div className="text-xs text-slate-500">Logged in system</div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

export default function AlertsPage() {
  const [page, setPage] = useState(1)
  const [sendingTest, setSendingTest] = useState(false)

  const {
    data,
    isLoading,
    error,
    refetch,
  } = useQuery<AlertsListResponse>({
    queryKey: ['alerts', page],
    queryFn: async () => (await alertsApi.list(page, 20)).data,
    staleTime: 30 * 1000,
  })

  const handleTestAlert = async () => {
    setSendingTest(true)
    try {
      const resp = await alertsApi.sendTest('email')
      toast.success('Test alert email sent! Check your inbox.')
      refetch()
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Test email failed'
      toast.error(msg)
    } finally {
      setSendingTest(false)
    }
  }

  const totalPages = data ? Math.ceil(data.total / 20) : 0

  return (
    <div className="p-4 md:p-6 max-w-4xl mx-auto space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Bell className="w-6 h-6 text-brand-400" />
            Alert Center
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            Real-time threshold breaches and email delivery history
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleTestAlert}
            disabled={sendingTest}
            className="btn-primary text-sm py-2 px-4 flex items-center gap-1.5"
          >
            <Send className="w-3.5 h-3.5" />
            {sendingTest ? 'Sending Test…' : 'Send Test Alert Email'}
          </button>
        </div>
      </div>

      {/* Disclaimer */}
      <div className="flex items-start gap-2 p-3 bg-blue-500/5 border border-blue-500/10 rounded-xl text-xs text-blue-400/70">
        <Info className="w-3.5 h-3.5 mt-0.5 flex-shrink-0" />
        <span>
          Delivery status shows whether the notification was accepted by the email/SMS provider — not necessarily delivered to your device. 
          Real delivery confirmation depends on provider callback support.
        </span>
      </div>

      {/* Alert list */}
      {isLoading ? (
        <div className="space-y-3">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="glass-card p-5">
              <Skeleton className="h-4 w-1/3 mb-3" />
              <Skeleton className="h-3 w-2/3" />
            </div>
          ))}
        </div>
      ) : error ? (
        <div className="glass-card p-8 text-center">
          <AlertTriangle className="w-10 h-10 text-red-400 mx-auto mb-3" />
          <p className="text-red-400">Failed to load alerts. Please try again.</p>
        </div>
      ) : !data?.items.length ? (
        <div className="glass-card p-12 text-center">
          <Bell className="w-12 h-12 text-slate-600 mx-auto mb-4" />
          <h3 className="text-white font-semibold mb-2">No Alerts Yet</h3>
          <p className="text-slate-400 text-sm max-w-sm mx-auto">
            You'll receive alerts here when air quality at your monitored locations
            crosses your configured AQI threshold.
          </p>
          <p className="text-slate-600 text-xs mt-3">
            Configure monitoring in Settings to get started.
          </p>
        </div>
      ) : (
        <>
          <div className="text-sm text-slate-500">
            {data.total} total alert{data.total !== 1 ? 's' : ''}
          </div>
          <div className="space-y-3">
            {data.items.map(alert => (
              <AlertCard key={alert.id} alert={alert} />
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-2 pt-4">
              <button
                onClick={() => setPage(p => Math.max(1, p - 1))}
                disabled={page === 1}
                className="btn-secondary text-sm py-2 px-4 disabled:opacity-40"
              >
                Previous
              </button>
              <span className="text-sm text-slate-400">
                {page} / {totalPages}
              </span>
              <button
                onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="btn-secondary text-sm py-2 px-4 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
