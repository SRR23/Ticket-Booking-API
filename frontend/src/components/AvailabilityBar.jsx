/** Shows how full a ticket type (or a whole event) is. */
export function AvailabilityBar({ available, total, showLabel = true }) {
  const takenPercent = total > 0 ? ((total - available) / total) * 100 : 100
  const barColor = available === 0 ? 'bg-slate-400' : takenPercent >= 80 ? 'bg-rose-500' : 'bg-emerald-500'
  return (
    <div>
      <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
        <div className={`h-full rounded-full ${barColor}`} style={{ width: `${takenPercent}%` }} />
      </div>
      {showLabel && (
        <p className="mt-1.5 text-xs text-slate-500">
          {available === 0 ? 'Sold out' : `${available} of ${total} left`}
        </p>
      )}
    </div>
  )
}
