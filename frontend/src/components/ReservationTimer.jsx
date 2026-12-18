import { Timer } from 'lucide-react'
import { useEffect, useRef } from 'react'

import { useCountdown } from '../hooks/useCountdown'
import { formatCountdown } from '../lib/format'

/**
 * Display-only countdown for a PENDING booking. The real expiry happens on
 * the server; when the timer hits zero we just ask the parent to refresh.
 */
export function ReservationTimer({ createdAt, expiresAt, onExpire, compact = false }) {
  const secondsLeft = useCountdown(expiresAt)
  const totalSeconds = Math.max(1, (new Date(expiresAt) - new Date(createdAt)) / 1000)
  const percentLeft = Math.min(100, (secondsLeft / totalSeconds) * 100)
  const isUrgent = secondsLeft <= 120

  const hasNotified = useRef(false)
  useEffect(() => {
    if (secondsLeft === 0 && !hasNotified.current) {
      hasNotified.current = true
      // The server expires the booking ~2s after the deadline.
      const timeoutId = setTimeout(() => onExpire?.(), 3000)
      return () => clearTimeout(timeoutId)
    }
    return undefined
  }, [secondsLeft, onExpire])

  const colorClass = isUrgent ? 'text-rose-600' : 'text-amber-600'
  const barClass = isUrgent ? 'bg-rose-500' : 'bg-amber-500'

  if (compact) {
    return (
      <span className={`inline-flex items-center gap-1.5 text-sm font-semibold tabular-nums ${colorClass}`}>
        <Timer className="size-4" />
        {secondsLeft > 0 ? formatCountdown(secondsLeft) : 'Expiring…'}
      </span>
    )
  }

  return (
    <div className={`rounded-xl p-4 ${isUrgent ? 'bg-rose-50' : 'bg-amber-50'}`}>
      <div className="flex items-center justify-between">
        <span className={`flex items-center gap-2 text-sm font-medium ${colorClass}`}>
          <Timer className="size-4" />
          {secondsLeft > 0 ? 'Seats held for you' : 'Reservation expired'}
        </span>
        <span className={`text-2xl font-bold tabular-nums ${colorClass}`}>{formatCountdown(secondsLeft)}</span>
      </div>
      <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/70">
        <div className={`h-full rounded-full transition-all duration-1000 ${barClass}`} style={{ width: `${percentLeft}%` }} />
      </div>
      <p className="mt-2 text-xs text-slate-600">
        Pay before the timer ends, otherwise the seats are released to other buyers.
      </p>
    </div>
  )
}
