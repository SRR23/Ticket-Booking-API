const STATUS_STYLES = {
  // bookings
  PENDING: { label: 'Awaiting payment', className: 'bg-amber-50 text-amber-700 ring-amber-200' },
  CONFIRMED: { label: 'Confirmed', className: 'bg-emerald-50 text-emerald-700 ring-emerald-200' },
  EXPIRED: { label: 'Expired', className: 'bg-slate-100 text-slate-600 ring-slate-200' },
  CANCELLED: { label: 'Cancelled', className: 'bg-rose-50 text-rose-700 ring-rose-200' },
  REFUNDED: { label: 'Refunded', className: 'bg-sky-50 text-sky-700 ring-sky-200' },
  // events
  DRAFT: { label: 'Draft', className: 'bg-slate-100 text-slate-600 ring-slate-200' },
  PUBLISHED: { label: 'Published', className: 'bg-emerald-50 text-emerald-700 ring-emerald-200' },
}

export function StatusBadge({ status }) {
  const style = STATUS_STYLES[status] ?? { label: status, className: 'bg-slate-100 text-slate-600 ring-slate-200' }
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${style.className}`}
    >
      <span className="size-1.5 rounded-full bg-current" />
      {style.label}
    </span>
  )
}
