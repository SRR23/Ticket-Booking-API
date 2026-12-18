import { TicketX } from 'lucide-react'
import { useState } from 'react'

import { bookingsApi } from '../api/endpoints'
import { BookingCard } from '../components/BookingCard'
import { ButtonLink, EmptyState, ErrorState, PageHeader, PageLoader } from '../components/ui'
import { useAsync } from '../hooks/useAsync'

const FILTERS = [
  { key: 'ALL', label: 'All', statuses: null },
  { key: 'PENDING', label: 'Awaiting payment', statuses: ['PENDING'] },
  { key: 'CONFIRMED', label: 'Confirmed', statuses: ['CONFIRMED'] },
  { key: 'PAST', label: 'Expired / cancelled / refunded', statuses: ['EXPIRED', 'CANCELLED', 'REFUNDED'] },
]

export function BookingsPage() {
  const { data: bookings, error, isLoading, reload, setData } = useAsync(() => bookingsApi.mine(), [])
  const [activeFilterKey, setActiveFilterKey] = useState('ALL')

  if (isLoading) return <PageLoader label="Loading your bookings…" />
  if (error) return <ErrorState error={error} onRetry={reload} />

  const activeFilter = FILTERS.find((filter) => filter.key === activeFilterKey)
  const visibleBookings = activeFilter.statuses
    ? bookings.filter((booking) => activeFilter.statuses.includes(booking.status))
    : bookings
  const countFor = (filter) =>
    filter.statuses ? bookings.filter((booking) => filter.statuses.includes(booking.status)).length : bookings.length

  const replaceBooking = (updatedBooking) =>
    setData(bookings.map((booking) => (booking.id === updatedBooking.id ? updatedBooking : booking)))

  return (
    <div>
      <PageHeader title="My Bookings" description="Pay pending reservations, view tickets and request refunds." />

      <div className="mb-6 flex gap-2 overflow-x-auto pb-1">
        {FILTERS.map((filter) => (
          <button
            key={filter.key}
            onClick={() => setActiveFilterKey(filter.key)}
            className={`flex shrink-0 items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition ${
              activeFilterKey === filter.key
                ? 'bg-slate-900 text-white shadow-sm'
                : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50'
            }`}
          >
            {filter.label}
            <span
              className={`rounded-full px-1.5 text-xs ${
                activeFilterKey === filter.key ? 'bg-white/20' : 'bg-slate-100 text-slate-500'
              }`}
            >
              {countFor(filter)}
            </span>
          </button>
        ))}
      </div>

      {visibleBookings.length === 0 ? (
        <EmptyState
          icon={TicketX}
          title={bookings.length === 0 ? 'No bookings yet' : 'Nothing here'}
          description={bookings.length === 0 ? 'Find an event you love and grab your seats.' : 'No bookings match this filter.'}
          action={
            bookings.length === 0 && <ButtonLink to="/">Browse events</ButtonLink>
          }
        />
      ) : (
        <div className="space-y-4">
          {visibleBookings.map((booking) => (
            <BookingCard key={booking.id} booking={booking} onUpdated={replaceBooking} onRefresh={reload} />
          ))}
        </div>
      )}
    </div>
  )
}
