import { Link } from 'react-router-dom'
import { WifiOff, RefreshCw } from 'lucide-react'

export default function OfflinePage() {
  return (
    <div className="min-h-screen bg-navy-950 flex flex-col items-center justify-center px-4">
      <WifiOff className="w-16 h-16 text-slate-400 mb-6" />
      <h1 className="text-2xl font-bold text-white mb-2">You're Offline</h1>
      <p className="text-slate-400 text-center mb-8 max-w-sm">
        No internet connection. Previously cached air quality data may be available in the app.
      </p>
      <button
        onClick={() => window.location.reload()}
        className="btn-primary flex items-center gap-2"
      >
        <RefreshCw className="w-4 h-4" />
        Try Again
      </button>
    </div>
  )
}
