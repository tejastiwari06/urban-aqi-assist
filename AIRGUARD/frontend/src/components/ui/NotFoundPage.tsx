import { Link } from 'react-router-dom'
import { Home, AlertTriangle } from 'lucide-react'

export default function NotFoundPage() {
  return (
    <div className="min-h-screen bg-navy-950 flex flex-col items-center justify-center px-4">
      <AlertTriangle className="w-16 h-16 text-amber-400 mb-6" />
      <h1 className="text-4xl font-bold text-white mb-2">404</h1>
      <p className="text-slate-400 text-lg mb-8 text-center">
        This page doesn't exist. The air quality here is unknown.
      </p>
      <Link to="/" className="btn-primary flex items-center gap-2">
        <Home className="w-4 h-4" />
        Back to Home
      </Link>
    </div>
  )
}
