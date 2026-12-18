import { ArrowRight, CalendarX2, MapPin, ShieldCheck, Sparkles, Timer } from 'lucide-react'
import { Link } from 'react-router-dom'

import { eventsApi } from '../api/endpoints'
import { AvailabilityBar } from '../components/AvailabilityBar'
import { Card, EmptyState, ErrorState, PageLoader } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import { dateParts, eventGradient, formatMoney, formatTime } from '../lib/format'

function EventCard({ event }) {
  const { day, month, weekday } = dateParts(event.starts_at)
  const seatsAvailable = event.ticket_types.reduce((sum, ticketType) => sum + ticketType.available_quantity, 0)
  const seatsTotal = event.ticket_types.reduce((sum, ticketType) => sum + ticketType.total_quantity, 0)
  const lowestPrice = Math.min(...event.ticket_types.map((ticketType) => ticketType.price))
  const isSoldOut = seatsAvailable === 0

  return (
    <Link to={`/events/${event.id}`} className="group flex">
      <Card className="flex w-full flex-col overflow-hidden transition duration-200 group-hover:-translate-y-1 group-hover:shadow-xl group-hover:shadow-indigo-500/10">
        <div className={`relative h-36 bg-gradient-to-br ${eventGradient(event.id)} p-5`}>
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(255,255,255,0.35),transparent_60%)]" />
          <div className="relative flex h-full items-start justify-between">
            <div className="rounded-xl bg-white/95 px-3 py-2 text-center shadow-lg">
              <p className="text-xs font-bold text-indigo-600">{month}</p>
              <p className="text-2xl leading-none font-extrabold text-slate-900">{day}</p>
            </div>
            {isSoldOut && (
              <span className="rounded-full bg-slate-900/80 px-3 py-1 text-xs font-bold text-white">SOLD OUT</span>
            )}
          </div>
        </div>
        {/* flex-1 + mt-auto on the footer keeps price rows aligned across cards of different heights. */}
        <div className="flex flex-1 flex-col gap-4 p-5">
          <div>
            {/* Always reserve two lines so short and long titles line up in the grid. */}
            <h3 className="line-clamp-2 min-h-14 text-lg font-semibold text-slate-900 group-hover:text-indigo-600">
              {event.title}
            </h3>
            <p className="mt-1 text-sm text-slate-500">
              {weekday} · {formatTime(event.starts_at)}
            </p>
            <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-500">
              <MapPin className="size-4 shrink-0" />
              <span className="truncate">{event.venue}</span>
            </p>
          </div>
          <AvailabilityBar available={seatsAvailable} total={seatsTotal} />
          <div className="mt-auto flex items-center justify-between border-t border-slate-100 pt-4">
            <div>
              <p className="text-xs text-slate-500">From</p>
              <p className="text-lg font-bold text-slate-900">{formatMoney(lowestPrice)}</p>
            </div>
            <span className="flex items-center gap-1 text-sm font-semibold text-indigo-600">
              {isSoldOut ? 'View' : 'Get tickets'}
              <ArrowRight className="size-4 transition group-hover:translate-x-0.5" />
            </span>
          </div>
        </div>
      </Card>
    </Link>
  )
}

const HIGHLIGHTS = [
  { icon: ShieldCheck, text: 'Never overbooked' },
  { icon: Timer, text: 'Seats held 10 minutes' },
  { icon: Sparkles, text: 'Fair refund policy' },
]

export function EventsPage() {
  const { data: events, error, isLoading, reload } = useAsync(() => eventsApi.list(), [])

  return (
    <div className="space-y-10">
      <section className="relative overflow-hidden rounded-3xl bg-slate-900 px-6 py-12 text-white sm:px-12 sm:py-16">
        <div className="absolute -top-24 -right-24 size-80 rounded-full bg-indigo-600/40 blur-3xl" />
        <div className="absolute -bottom-32 -left-16 size-80 rounded-full bg-fuchsia-600/30 blur-3xl" />
        <div className="relative max-w-2xl">
          <p className="mb-3 inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold ring-1 ring-white/20">
            <Sparkles className="size-3.5" /> Live events in Bangladesh
          </p>
          <h1 className="text-3xl font-extrabold tracking-tight sm:text-5xl">
            Your next live experience,{' '}
            <span className="bg-gradient-to-r from-indigo-300 to-fuchsia-300 bg-clip-text text-transparent">
              one click away
            </span>
          </h1>
          <p className="mt-4 text-slate-300 sm:text-lg">
            VIP or Regular, concerts or shows. Book in seconds; your seat is really yours.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            {HIGHLIGHTS.map(({ icon: Icon, text }) => (
              <span key={text} className="flex items-center gap-2 rounded-xl bg-white/10 px-3 py-2 text-sm">
                <Icon className="size-4 text-indigo-300" /> {text}
              </span>
            ))}
          </div>
        </div>
      </section>

      <section>
        <div className="mb-6 flex items-end justify-between">
          <div>
            <h2 className="text-2xl font-bold tracking-tight">Upcoming events</h2>
            <p className="text-sm text-slate-500">Live availability, updated as people book.</p>
          </div>
        </div>
        {isLoading ? (
          <PageLoader label="Loading events…" />
        ) : error ? (
          <ErrorState error={error} onRetry={reload} />
        ) : events.length === 0 ? (
          <EmptyState icon={CalendarX2} title="No upcoming events" description="Check back soon for new shows." />
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {events.map((event) => (
              <EventCard key={event.id} event={event} />
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
