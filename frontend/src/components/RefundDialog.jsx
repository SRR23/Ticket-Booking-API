import { Loader2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { toast } from 'sonner'

import { bookingsApi } from '../api/endpoints'
import { formatMoney } from '../lib/format'
import { ConfirmDialog } from './ConfirmDialog'

/**
 * Loads the server's refund quote, shows the policy, then requests the refund.
 * Render it only while open so each opening starts with a fresh quote.
 */
export function RefundDialog({ bookingId, onClose, onRefunded }) {
  const [quote, setQuote] = useState(null)
  const [quoteError, setQuoteError] = useState(null)
  const [isRefunding, setIsRefunding] = useState(false)

  useEffect(() => {
    bookingsApi.refundQuote(bookingId).then(setQuote).catch(setQuoteError)
  }, [bookingId])

  async function confirmRefund() {
    setIsRefunding(true)
    try {
      const updatedBooking = await bookingsApi.refund(bookingId)
      toast.success(`Refund of ${formatMoney(updatedBooking.refund.amount)} processed.`)
      onRefunded(updatedBooking)
    } catch (error) {
      toast.error(error.message)
    } finally {
      setIsRefunding(false)
    }
  }

  let confirmLabel = 'Refund'
  if (quote) confirmLabel = quote.is_refundable ? `Refund ${formatMoney(quote.refund_amount)}` : 'Not refundable'

  return (
    <ConfirmDialog
      isOpen
      title="Request a refund"
      confirmLabel={confirmLabel}
      confirmVariant="danger"
      isConfirming={isRefunding}
      isConfirmDisabled={!quote?.is_refundable}
      onConfirm={confirmRefund}
      onClose={onClose}
    >
      {quoteError ? (
        <p className="rounded-xl bg-rose-50 p-4 text-rose-700">{quoteError.message}</p>
      ) : !quote ? (
        <div className="flex items-center gap-2 py-4">
          <Loader2 className="size-4 animate-spin" /> Checking the refund policy…
        </div>
      ) : (
        <div className="space-y-4">
          <div className={`rounded-xl p-4 ${quote.is_refundable ? 'bg-sky-50' : 'bg-rose-50'}`}>
            {quote.is_refundable ? (
              <p>
                The event starts in <b>{Math.floor(quote.hours_until_event)} hours</b>, so you get{' '}
                <b>{quote.refund_percent}%</b> back: <b className="text-sky-700">{formatMoney(quote.refund_amount)}</b>.
              </p>
            ) : (
              <p className="text-rose-700">
                The event starts in {Math.max(0, Math.floor(quote.hours_until_event))} hours. Refunds are closed within
                24 hours of the event.
              </p>
            )}
          </div>
          <div>
            <p className="mb-1 font-medium text-slate-700">Refund policy</p>
            <ul className="list-inside list-disc space-y-0.5 text-slate-500">
              <li>48 hours or more before the event: 100%</li>
              <li>24 – 48 hours: 50%</li>
              <li>Less than 24 hours: no refund</li>
              <li>Event cancelled by the organizer: 100%</li>
            </ul>
            <p className="mt-2 text-xs text-slate-400">Promo code uses are not restored after a refund.</p>
          </div>
        </div>
      )}
    </ConfirmDialog>
  )
}
