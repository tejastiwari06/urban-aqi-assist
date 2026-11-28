import clsx from 'clsx'
import { getAQICategory } from '../../types'

interface AQIBadgeProps {
  aqi?: number
  category?: string
  system?: string
  size?: 'sm' | 'md' | 'lg'
  className?: string
}

export default function AQIBadge({ aqi, category, system, size = 'md', className }: AQIBadgeProps) {
  const cat = aqi != null ? getAQICategory(aqi, system) : null
  const label = category || cat?.label || 'Unknown'
  const color = cat?.color || '#888'

  const sizeClasses = {
    sm: 'text-xs px-2 py-0.5',
    md: 'text-sm px-3 py-1',
    lg: 'text-base px-4 py-1.5',
  }

  return (
    <span
      className={clsx('inline-flex items-center rounded-full font-semibold', sizeClasses[size], className)}
      style={{
        color: color,
        backgroundColor: `${color}20`,
        border: `1px solid ${color}40`,
      }}
    >
      {label}
    </span>
  )
}
