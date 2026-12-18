import { CalendarDays, CreditCard, MapPin, RotateCcw, Tag, XCircle } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'

import { bookingsApi } from '../api/endpoints'
import { formatDateTime, formatMoney } from '../lib/format'
import { ConfirmDialog } from './ConfirmDialog'
import { RefundDialog } from './RefundDialog'
import { ReservationTimer } from './ReservationTimer'
import { StatusBadge } from './StatusBadge'
import { Button, Card } from './ui'

/**
 * A booking with all the actions its status allows.
 * `onUpdated(booking)` receives the server's fresh copy after an action;
 * `onRefresh()` asks the parent to reload (e.g. after the timer runs out).
 */
export function BookingCard({ booking, onUpdated, onRefresh, isDetailed = false }) {
  const [busyAction, setBusyAction] = useState(null)
  const [isCancelDialogOpen, setIsCancelDialogOpen] = useState(false)
  const [isRefundDialogOpen, setIsRefundDialogOpen] = useState(false)
  const isPending = booking.status === 'PENDING'

  async function runAction(actionName, action, successMessage) {
    setBusyAction(actionName)
    try {
      const updatedBooking = await action()
      toast.success(successMessage)
      onUpdated?.(updatedBooking)
      return true
    } catch (error) {
      toast.error(error.message)
      onRefresh?.()
      return false
    } finally {
      setBusyAction(null)
    }
  }

  const payNow = () =>
    runAction('pay', () => bookingsApi.pay(booking.id, true), 'Payment successful — your tickets are confirmed! 🎉')
  const simulateDeclinedPayment = () =>
    runAction('decline', () => bookingsApi.pay(booking.id, false), '')
  const cancelReservation = async () => {
    const isDone = await runAction('cancel', () => bookingsApi.cancel(booking.id), 'Reservation cancelled, seats released.')
    if (isDone) setIsCancelDialogOpen(false)
  }

  return (
    <Card className="overflow-hidden">
      <div className="flex flex-col gap-4 p-5 sm:p-6">
        {/* Header */}
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={booking.status} />
              <span className="font-mono text-xs font-semibold tracking-wider text-slate-400">{booking.reference}</span>
            </div>
            <Link
              to={`/bookings/${booking.id}`}
              className="mt-2 block text-lg font-semibold text-slate-900 hover:text-indigo-600"
            >
              {booking.event.title}
            </Link>
            <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-500">
              <span className="flex items-center gap-1.5">
                <CalendarDays className="size-4" />
                {formatDateTime(booking.event.starts_at)}
              </span>
              <span className="flex items-center gap-1.5">
                <MapPin className="size-4" />
                {booking.event.venue}
              </span>
            </div>
          </div>
          <div className="text-right">
            <p className="text-xs text-slate-500">Total</p>
            <p className="text-xl font-bold text-slate-900">{formatMoney(booking.total_amount)}</p>
            {isPending && !isDetailed && (
              <ReservationTimer createdAt={booking.created_at} expiresAt={booking.expires_at} onExpire={onRefresh} compact />
            )}
          </div>
        </div>

        {/* Line items */}
        <div className="rounded-xl bg-slate-50 p-4">
          <ul className="space-y-2 text-sm">
            {booking.items.map((item) => (
              <li key={item.ticket_type_id} className="flex justify-between">
                <span className="text-slate-700">
                  <span className="font-semibold">{item.quantity}×</span> {item.ticket_type_name}
                  <span className="text-slate-400"> @ {formatMoney(item.unit_price)}</span>
                </span>
                <span className="font-medium text-slate-900">{formatMoney(item.line_total)}</span>
              </li>
            ))}
          </ul>
          {booking.discount_amount > 0 && (
            <div className="mt-3 flex justify-between border-t border-slate-200 pt-3 text-sm">
              <span className="flex items-center gap-1.5 text-emerald-700">
                <Tag className="size-4" /> Promo {booking.applied_promo_code}
              </span>
              <span className="font-medium text-emerald-700">−{formatMoney(booking.discount_amount)}</span>
            </div>
          )}
          {booking.refund && (
            <div className="mt-3 flex justify-between border-t border-slate-200 pt-3 text-sm">
              <span className="flex items-center gap-1.5 text-sky-700">
                <RotateCcw className="size-4" />
                Refunded {booking.refund.refund_percent}%
                {booking.refund.reason === 'EVENT_CANCELLED' && ' (event cancelled)'}
              </span>
              <span className="font-medium text-sky-700">{formatMoney(booking.refund.amount)}</span>
            </div>
          )}
        </div>

        {isPending && isDetailed && (
          <ReservationTimer createdAt={booking.created_at} expiresAt={booking.expires_at} onExpire={onRefresh} />
        )}

        {/* Actions */}
        {isPending && (
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="success" onClick={payNow} isLoading={busyAction === 'pay'} disabled={busyAction !== null}>
              <CreditCard className="size-4" />
              Pay {formatMoney(booking.total_amount)}
            </Button>
            <Button variant="secondary" onClick={() => setIsCancelDialogOpen(true)} disabled={busyAction !== null}>
              <XCircle className="size-4" />
              Cancel
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={simulateDeclinedPayment}
              isLoading={busyAction === 'decline'}
              disabled={busyAction !== null}
              title="Demo: simulate a card being declined"
            >
              Simulate declined card
            </Button>
          </div>
        )}
        {booking.status === 'CONFIRMED' && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-emerald-50 p-4">
            <p className="text-sm text-emerald-800">
              Show reference <span className="font-mono font-bold">{booking.reference}</span> at the entrance.
            </p>
            <Button variant="secondary" size="sm" onClick={() => setIsRefundDialogOpen(true)}>
              <RotateCcw className="size-4" />
              Request refund
            </Button>
          </div>
        )}
      </div>

      <ConfirmDialog
        isOpen={isCancelDialogOpen}
        title="Cancel this reservation?"
        confirmLabel="Cancel reservation"
        confirmVariant="danger"
        isConfirming={busyAction === 'cancel'}
        onConfirm={cancelReservation}
        onClose={() => setIsCancelDialogOpen(false)}
      >
        Your seats will be released immediately so other people can buy them.
      </ConfirmDialog>

      {isRefundDialogOpen && (
        <RefundDialog
          bookingId={booking.id}
          onClose={() => setIsRefundDialogOpen(false)}
          onRefunded={(updatedBooking) => {
            setIsRefundDialogOpen(false)
            onUpdated?.(updatedBooking)
          }}
        />
      )}
    </Card>
  )
}
