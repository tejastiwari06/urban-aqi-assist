import { getAQICategory } from '../../types'
import clsx from 'clsx'

interface AQIGaugeProps {
  aqi?: number
  system?: string
  category?: string
  size?: 'sm' | 'md' | 'lg'
  className?: string
}

export default function AQIGauge({ aqi, system, category, size = 'md', className }: AQIGaugeProps) {
  const cat = aqi != null ? getAQICategory(aqi, system) : null
  const displayCategory = category || cat?.label || 'Unknown'
  const color = cat?.color || '#888'

  // SVG gauge parameters
  const radius = size === 'lg' ? 80 : size === 'md' ? 60 : 44
  const strokeWidth = size === 'lg' ? 10 : size === 'md' ? 8 : 6
  const cx = radius + strokeWidth
  const cy = radius + strokeWidth
  const viewBoxSize = (radius + strokeWidth) * 2

  // Arc calculation: 240 degree arc (from -120° to 120°, bottom 60° hidden)
  const startAngle = -210  // degrees
  const endAngle = 30      // degrees
  const arcSpan = endAngle - startAngle  // 240°

  const toRad = (deg: number) => (deg * Math.PI) / 180
  const getPoint = (angle: number, r: number) => ({
    x: cx + r * Math.cos(toRad(angle)),
    y: cy + r * Math.sin(toRad(angle)),
  })

  const arcPath = (start: number, end: number, r: number) => {
    const s = getPoint(start, r)
    const e = getPoint(end, r)
    const largeArc = end - start > 180 ? 1 : 0
    return `M ${s.x} ${s.y} A ${r} ${r} 0 ${largeArc} 1 ${e.x} ${e.y}`
  }

  const fillPercent = aqi != null ? Math.min(aqi / 500, 1) : 0
  const fillEndAngle = startAngle + arcSpan * fillPercent

  const textSize = size === 'lg' ? 'text-5xl' : size === 'md' ? 'text-3xl' : 'text-2xl'
  const catSize = size === 'lg' ? 'text-sm' : 'text-xs'

  return (
    <div className={clsx('flex flex-col items-center', className)}>
      <div className="relative">
        <svg
          width={viewBoxSize}
          height={viewBoxSize * 0.75}
          viewBox={`0 0 ${viewBoxSize} ${viewBoxSize * 0.75}`}
          aria-label={`AQI gauge: ${aqi ?? 'unknown'} — ${displayCategory}`}
          role="img"
        >
          {/* Background arc */}
          <path
            d={arcPath(startAngle, endAngle, radius)}
            fill="none"
            stroke="rgba(255,255,255,0.08)"
            strokeWidth={strokeWidth}
            strokeLinecap="round"
          />
          {/* Filled arc */}
          {aqi != null && aqi > 0 && (
            <path
              d={arcPath(startAngle, fillEndAngle, radius)}
              fill="none"
              stroke={color}
              strokeWidth={strokeWidth}
              strokeLinecap="round"
              style={{
                filter: `drop-shadow(0 0 8px ${color}80)`,
                transition: 'all 1.2s cubic-bezier(0.4, 0, 0.2, 1)',
              }}
            />
          )}
          {/* Center text */}
          <text
            x={cx}
            y={cy * 0.9}
            textAnchor="middle"
            dominantBaseline="middle"
            fill="white"
            fontSize={size === 'lg' ? '36' : size === 'md' ? '28' : '20'}
            fontWeight="800"
            fontFamily="Inter, system-ui, sans-serif"
          >
            {aqi != null ? aqi : '—'}
          </text>
        </svg>
      </div>
      {/* Category label */}
      <div
        className={clsx('font-semibold mt-1', catSize)}
        style={{ color }}
        aria-live="polite"
      >
        {displayCategory}
      </div>
    </div>
  )
}
