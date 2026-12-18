import { ArrowLeft, CalendarDays, Clock, Info, MapPin, Minus, Plus, Tag, X } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { toast } from 'sonner'

import { bookingsApi, eventsApi, promoApi } from '../api/endpoints'
import { AvailabilityBar } from '../components/AvailabilityBar'
import { StatusBadge } from '../components/StatusBadge'
import { Button, Card, ErrorState, Input, PageLoader } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useAsync } from '../hooks/useAsync'
import { clearCartDraft, readCartDraft, saveCartDraft } from '../lib/cartDraft'
import { eventGradient, formatDateTime, formatMoney } from '../lib/format'

// Mirrors the backend's MAX_TICKETS_PER_BOOKING (the server enforces it anyway).
const MAX_TICKETS_PER_BOOKING = 10

function QuantityStepper({ value, maximum, onChange }) {
  return (
    <div className="flex items-center gap-1 rounded-xl bg-slate-100 p-1">
      <button
        type="button"
        className="flex size-8 items-center justify-center rounded-lg text-slate-600 transition hover:bg-white hover:shadow-sm disabled:opacity-30"
        onClick={() => onChange(value - 1)}
        disabled={value === 0}
        aria-label="Decrease quantity"
      >
        <Minus className="size-4" />
      </button>
      <span className="w-8 text-center font-semibold tabular-nums">{value}</span>
      <button
        type="button"
        className="flex size-8 items-center justify-center rounded-lg text-slate-600 transition hover:bg-white hover:shadow-sm disabled:opacity-30"
        onClick={() => onChange(value + 1)}
        disabled={value >= maximum}
        aria-label="Increase quantity"
      >
        <Plus className="size-4" />
      </button>
    </div>
  )
}

export function EventDetailPage() {
  const { eventId } = useParams()
  const navigate = useNavigate()
  const { currentUser } = useAuth()
  const { data: event, error, isLoading, reload } = useAsync(() => eventsApi.get(eventId), [eventId])

  // A selection saved before a guest was sent to log in (read once on mount).
  const [restoredDraft] = useState(() => readCartDraft(eventId))

  // ticketTypeId -> quantity selected
  const [quantities, setQuantities] = useState(() => restoredDraft?.quantities ?? {})
  const [promoInput, setPromoInput] = useState(() => restoredDraft?.promoInput ?? '')
  const [appliedPromoCode, setAppliedPromoCode] = useState(null)
  const [promoPreview, setPromoPreview] = useState(null)
  const [isApplyingPromo, setIsApplyingPromo] = useState(false)
  const [isReserving, setIsReserving] = useState(false)

  const selectedItems = useMemo(
    () =>
      Object.entries(quantities)
        .filter(([, quantity]) => quantity > 0)
        .map(([ticketTypeId, quantity]) => ({ ticket_type_id: Number(ticketTypeId), quantity })),
    [quantities],
  )
  const totalTickets = selectedItems.reduce((sum, item) => sum + item.quantity, 0)
  const subtotal = (event?.ticket_types ?? []).reduce(
    (sum, ticketType) => sum + ticketType.price * (quantities[ticketType.id] ?? 0),
    0,
  )

  // Re-price the promo whenever the cart changes so the discount shown is always current.
  const cartSignature = JSON.stringify(selectedItems)
  useEffect(() => {
    if (!appliedPromoCode || selectedItems.length === 0) return undefined
    let isStale = false
    promoApi
      .preview({ event_id: Number(eventId), code: appliedPromoCode, items: selectedItems })
      .then((preview) => !isStale && setPromoPreview(preview))
      .catch((previewError) => {
        if (isStale) return
        toast.error(previewError.message)
        setAppliedPromoCode(null)
      })
    return () => {
      isStale = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [appliedPromoCode, cartSignature, eventId])

  // The draft is single-use. Clearing happens in an effect (not the state initializer above)
  // because React StrictMode calls initializers twice in development.
  useEffect(() => {
    if (restoredDraft) clearCartDraft()
  }, [restoredDraft])

  function setQuantity(ticketTypeId, quantity) {
    setQuantities((previous) => ({ ...previous, [ticketTypeId]: Math.max(0, quantity) }))
  }

  function requireCustomerLogin() {
    if (!currentUser) {
      saveCartDraft(eventId, { quantities, promoInput })
      toast.info('Please log in to continue. Your selection will be kept.')
      navigate(`/login?next=/events/${eventId}`)
      return false
    }
    if (currentUser.role !== 'CUSTOMER') {
      toast.error('Only customer accounts can book tickets.')
      return false
    }
    return true
  }

  async function applyPromo(formEvent) {
    formEvent.preventDefault()
    const code = promoInput.trim()
    if (!code || !requireCustomerLogin()) return
    if (selectedItems.length === 0) {
      toast.info('Select tickets first, then apply a promo code.')
      return
    }
    setIsApplyingPromo(true)
    try {
      const preview = await promoApi.preview({ event_id: Number(eventId), code, items: selectedItems })
      setAppliedPromoCode(preview.code)
      setPromoPreview(preview)
      toast.success(`Promo ${preview.code} applied!`)
    } catch (promoError) {
      toast.error(promoError.message)
    } finally {
      setIsApplyingPromo(false)
    }
  }

  function removePromo() {
    setAppliedPromoCode(null)
    setPromoInput('')
  }

  async function reserveTickets() {
    if (!requireCustomerLogin()) return
    setIsReserving(true)
    try {
      const booking = await bookingsApi.create({
        event_id: Number(eventId),
        items: selectedItems,
        promo_code: appliedPromoCode ?? undefined,
      })
      toast.success('Seats reserved! Complete payment within 10 minutes.')
      navigate(`/bookings/${booking.id}`)
    } catch (reserveError) {
      toast.error(reserveError.message)
      // Someone may have taken the seats: show fresh availability.
      if (reserveError.status === 409) reload()
    } finally {
      setIsReserving(false)
    }
  }

  if (isLoading) return <PageLoader />
  if (error) return <ErrorState error={error} onRetry={reload} />

  const isBookable = event.status === 'PUBLISHED' && new Date(event.starts_at) > new Date()
  // A preview only counts while a code is applied and the cart isn't empty.
  const discount = appliedPromoCode && selectedItems.length > 0 ? (promoPreview?.discount_amount ?? 0) : 0

  return (
    <div className="space-y-6">
      <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 hover:text-slate-900">
        <ArrowLeft className="size-4" /> All events
      </Link>

      <section className={`relative overflow-hidden rounded-3xl bg-gradient-to-br ${eventGradient(event.id)} p-8 text-white sm:p-12`}>
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(255,255,255,0.3),transparent_55%)]" />
        <div className="relative">
          {event.status !== 'PUBLISHED' && (
            <div className="mb-3">
              <StatusBadge status={event.status} />
            </div>
          )}
          <h1 className="max-w-3xl text-3xl font-extrabold tracking-tight sm:text-4xl">{event.title}</h1>
          <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-white/90">
            <span className="flex items-center gap-2">
              <CalendarDays className="size-5" /> {formatDateTime(event.starts_at)}
            </span>
            <span className="flex items-center gap-2">
              <MapPin className="size-5" /> {event.venue}
            </span>
          </div>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
        {/* Left: ticket selection */}
        <div className="space-y-6">
          {event.description && (
            <Card className="p-6">
              <h2 className="mb-2 font-semibold text-slate-900">About this event</h2>
              <p className="whitespace-pre-line text-slate-600">{event.description}</p>
            </Card>
          )}

          <Card className="p-6">
            <h2 className="mb-4 font-semibold text-slate-900">Choose your tickets</h2>
            <div className="space-y-3">
              {event.ticket_types.map((ticketType) => {
                const selectedQuantity = quantities[ticketType.id] ?? 0
                const maximum = Math.min(
                  ticketType.available_quantity,
                  MAX_TICKETS_PER_BOOKING - (totalTickets - selectedQuantity),
                )
                const isSoldOut = ticketType.available_quantity === 0
                return (
                  <div
                    key={ticketType.id}
                    className={`flex flex-col gap-4 rounded-xl p-4 ring-1 transition sm:flex-row sm:items-center ${
                      selectedQuantity > 0 ? 'bg-indigo-50/60 ring-indigo-200' : 'ring-slate-200'
                    } ${isSoldOut ? 'opacity-60' : ''}`}
                  >
                    <div className="flex-1">
                      <div className="flex items-baseline justify-between gap-4 sm:justify-start">
                        <p className="text-base font-semibold text-slate-900">{ticketType.name}</p>
                        <p className="text-lg font-bold text-indigo-600">{formatMoney(ticketType.price)}</p>
                      </div>
                      <div className="mt-2 max-w-xs">
                        <AvailabilityBar available={ticketType.available_quantity} total={ticketType.total_quantity} />
                      </div>
                    </div>
                    {isBookable && !isSoldOut && (
                      <QuantityStepper
                        value={selectedQuantity}
                        maximum={maximum}
                        onChange={(quantity) => setQuantity(ticketType.id, quantity)}
                      />
                    )}
                  </div>
                )
              })}
            </div>
            <p className="mt-4 flex items-center gap-1.5 text-xs text-slate-500">
              <Info className="size-3.5" /> Up to {MAX_TICKETS_PER_BOOKING} tickets per booking.
            </p>
          </Card>
        </div>

        {/* Right: order summary */}
        <div className="lg:sticky lg:top-24 lg:self-start">
          <Card className="p-6">
            <h2 className="mb-4 font-semibold text-slate-900">Order summary</h2>

            {selectedItems.length === 0 ? (
              <p className="rounded-xl bg-slate-50 p-4 text-center text-sm text-slate-500">No tickets selected yet.</p>
            ) : (
              <ul className="space-y-2 text-sm">
                {event.ticket_types
                  .filter((ticketType) => quantities[ticketType.id] > 0)
                  .map((ticketType) => (
                    <li key={ticketType.id} className="flex justify-between">
                      <span className="text-slate-600">
                        {quantities[ticketType.id]}× {ticketType.name}
                      </span>
                      <span className="font-medium">{formatMoney(ticketType.price * quantities[ticketType.id])}</span>
                    </li>
                  ))}
              </ul>
            )}

            {/* Promo code */}
            <div className="mt-5 border-t border-slate-100 pt-5">
              {appliedPromoCode ? (
                <div className="flex items-center justify-between rounded-xl bg-emerald-50 px-3 py-2 text-sm">
                  <span className="flex items-center gap-2 font-semibold text-emerald-700">
                    <Tag className="size-4" /> {appliedPromoCode}
                  </span>
                  <button onClick={removePromo} className="text-emerald-700 hover:text-emerald-900" aria-label="Remove promo">
                    <X className="size-4" />
                  </button>
                </div>
              ) : (
                <form onSubmit={applyPromo} className="flex gap-2">
                  <Input
                    placeholder="Promo code"
                    value={promoInput}
                    onChange={(changeEvent) => setPromoInput(changeEvent.target.value.toUpperCase())}
                    disabled={!isBookable}
                  />
                  <Button type="submit" variant="secondary" isLoading={isApplyingPromo} disabled={!isBookable}>
                    Apply
                  </Button>
                </form>
              )}
            </div>

            <div className="mt-5 space-y-2 border-t border-slate-100 pt-5 text-sm">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal</span>
                <span>{formatMoney(subtotal)}</span>
              </div>
              {discount > 0 && (
                <div className="flex justify-between text-emerald-700">
                  <span>Discount</span>
                  <span>−{formatMoney(discount)}</span>
                </div>
              )}
              <div className="flex justify-between pt-2 text-lg font-bold text-slate-900">
                <span>Total</span>
                <span>{formatMoney(subtotal - discount)}</span>
              </div>
            </div>

            <Button
              size="lg"
              className="mt-5 w-full"
              onClick={reserveTickets}
              isLoading={isReserving}
              disabled={!isBookable || totalTickets === 0}
            >
              {!isBookable
                ? 'Sales closed'
                : currentUser
                  ? `Reserve ${totalTickets || ''} ticket${totalTickets === 1 ? '' : 's'}`
                  : 'Log in to reserve'}
            </Button>
            <p className="mt-3 flex items-start gap-1.5 text-xs text-slate-500">
              <Clock className="mt-0.5 size-3.5 shrink-0" />
              Your seats are held for 10 minutes while you pay. The final price is confirmed by the server.
            </p>
          </Card>
        </div>
      </div>
    </div>
  )
}
