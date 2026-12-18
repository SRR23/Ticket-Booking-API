import { Banknote, CalendarPlus, Landmark, Percent, RotateCcw, Ticket, Wallet } from 'lucide-react'
import { Link } from 'react-router-dom'

import { organizerApi } from '../../api/endpoints'
import { StatusBadge } from '../../components/StatusBadge'
import { ButtonLink, Card, EmptyState, ErrorState, PageHeader, PageLoader, StatCard } from '../../components/ui'
import { useAuth } from '../../context/AuthContext'
import { useAsync } from '../../hooks/useAsync'
import { formatDateTime, formatMoney } from '../../lib/format'

export function DashboardPage() {
  const { currentUser } = useAuth()
  const { data: dashboard, error, isLoading, reload } = useAsync(() => organizerApi.dashboard(), [])

  if (isLoading) return <PageLoader label="Crunching your numbers…" />
  if (error) return <ErrorState error={error} onRetry={reload} />

  const { revenue } = dashboard
  // Admins see every organizer's events, so the platform's income (the fee) is "their" number,
  // and they don't create events themselves (an event they created would be owned by the admin).
  const isAdmin = currentUser.role === 'ADMIN'
  const newEventButton = isAdmin ? null : (
    <ButtonLink to="/organizer/events/new">
      <CalendarPlus className="size-4" /> New event
    </ButtonLink>
  )
  const feeLabel = `${revenue.platform_fee_percent}%`

  return (
    <div className="space-y-8">
      <PageHeader
        title={isAdmin ? 'Platform overview' : 'Organizer dashboard'}
        description={
          isAdmin
            ? `Every organizer's events. The platform keeps ${feeLabel} of the money retained after refunds.`
            : `Earnings are after the ${feeLabel} platform fee, which applies to money kept after refunds.`
        }
        actions={newEventButton}
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Tickets sold" value={dashboard.tickets_sold} hint={`${dashboard.tickets_refunded} refunded`} icon={Ticket} />
        <StatCard label="Retained revenue" value={formatMoney(revenue.retained_revenue)} hint={`Gross ${formatMoney(revenue.gross_revenue)}`} icon={Banknote} tone="sky" />
        {isAdmin ? (
          <>
            <StatCard label="Paid to organizers" value={formatMoney(revenue.organizer_earnings)} icon={Wallet} tone="amber" />
            <StatCard label={`Platform revenue (${feeLabel})`} value={formatMoney(revenue.platform_fee)} icon={Percent} tone="emerald" />
          </>
        ) : (
          <>
            <StatCard label={`Platform fee (${feeLabel})`} value={formatMoney(revenue.platform_fee)} icon={Percent} tone="amber" />
            <StatCard label="Your earnings" value={formatMoney(revenue.organizer_earnings)} icon={Wallet} tone="emerald" />
          </>
        )}
      </div>

      <Card className="overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <h2 className="font-semibold text-slate-900">Events</h2>
          <span className="text-sm text-slate-500">{dashboard.total_events} total</span>
        </div>
        {dashboard.events.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={CalendarPlus}
              title="No events yet"
              description={
                isAdmin
                  ? 'No organizer has created an event yet.'
                  : 'Create your first event, add VIP and Regular tickets, then publish it.'
              }
              action={newEventButton}
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold tracking-wide text-slate-500 uppercase">
                <tr>
                  <th className="px-6 py-3">Event</th>
                  {isAdmin && <th className="px-6 py-3">Organizer</th>}
                  <th className="px-6 py-3">Status</th>
                  <th className="px-6 py-3 text-right">Sold</th>
                  <th className="px-6 py-3 text-right">Pending</th>
                  <th className="px-6 py-3 text-right">Refunds</th>
                  <th className="px-6 py-3 text-right whitespace-nowrap">{isAdmin ? 'Platform fee' : 'Earnings'}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {dashboard.events.map((eventReport) => {
                  const capacity = eventReport.ticket_types.reduce((sum, ticketType) => sum + ticketType.total_quantity, 0)
                  return (
                    <tr key={eventReport.event_id} className="transition hover:bg-slate-50">
                      <td className="px-6 py-4">
                        <Link
                          to={`/organizer/events/${eventReport.event_id}`}
                          className="font-semibold text-slate-900 hover:text-indigo-600"
                        >
                          {eventReport.title}
                        </Link>
                        <p className="text-xs text-slate-500">{formatDateTime(eventReport.starts_at)}</p>
                      </td>
                      {isAdmin && <td className="px-6 py-4 whitespace-nowrap text-slate-600">{eventReport.organizer_name}</td>}
                      <td className="px-6 py-4">
                        <StatusBadge status={eventReport.status} />
                      </td>
                      <td className="px-6 py-4 text-right tabular-nums">
                        {eventReport.tickets_sold}
                        <span className="text-slate-400"> / {capacity}</span>
                      </td>
                      <td className="px-6 py-4 text-right tabular-nums">{eventReport.pending_bookings}</td>
                      <td className="px-6 py-4 text-right tabular-nums">
                        {eventReport.revenue.refunded_amount > 0 ? (
                          <span className="inline-flex items-center gap-1 text-sky-700">
                            <RotateCcw className="size-3.5" />
                            {formatMoney(eventReport.revenue.refunded_amount)}
                          </span>
                        ) : (
                          '—'
                        )}
                      </td>
                      <td className="px-6 py-4 text-right font-semibold text-emerald-700 tabular-nums">
                        {formatMoney(
                          isAdmin ? eventReport.revenue.platform_fee : eventReport.revenue.organizer_earnings,
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <p className="flex items-center gap-2 text-xs text-slate-500">
        <Landmark className="size-4" />
        Only paid tickets count as sold. Pending reservations hold seats for up to 10 minutes.
      </p>
    </div>
  )
}
