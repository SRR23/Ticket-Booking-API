import { ArrowLeft } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'

import { bookingsApi } from '../api/endpoints'
import { BookingCard } from '../components/BookingCard'
import { ErrorState, PageLoader } from '../components/ui'
import { useAsync } from '../hooks/useAsync'

/** Checkout / ticket page for a single booking. */
export function BookingDetailPage() {
  const { bookingId } = useParams()
  const { data: booking, error, isLoading, reload, setData } = useAsync(() => bookingsApi.get(bookingId), [bookingId])

  if (isLoading) return <PageLoader />
  if (error) return <ErrorState error={error} onRetry={reload} />

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <Link
        to="/bookings"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 hover:text-slate-900"
      >
        <ArrowLeft className="size-4" /> My bookings
      </Link>
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          {booking.status === 'PENDING' ? 'Complete your payment' : 'Booking details'}
        </h1>
        <p className="mt-1 text-sm text-slate-500">Booked on {new Date(booking.created_at).toLocaleString()}</p>
      </div>
      <BookingCard booking={booking} onUpdated={setData} onRefresh={reload} isDetailed />
    </div>
  )
}
