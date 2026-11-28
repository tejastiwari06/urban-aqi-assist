import { Leaf } from 'lucide-react'

export default function LoadingScreen() {
  return (
    <div className="min-h-screen bg-navy-950 flex flex-col items-center justify-center">
      <div className="w-16 h-16 bg-brand-500/10 border border-brand-500/30 rounded-2xl flex items-center justify-center mb-6 animate-pulse">
        <Leaf className="w-8 h-8 text-brand-400" />
      </div>
      <div className="text-brand-400 font-bold text-xl mb-2">AIRGUARD</div>
      <div className="flex gap-1.5 mt-4">
        {[0, 1, 2].map(i => (
          <div
            key={i}
            className="w-2 h-2 bg-brand-500 rounded-full animate-bounce"
            style={{ animationDelay: `${i * 0.15}s` }}
          />
        ))}
      </div>
    </div>
  )
}
