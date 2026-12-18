import {
  ArrowLeft,
  Ban,
  Banknote,
  CalendarDays,
  ExternalLink,
  Hourglass,
  MapPin,
  Percent,
  Plus,
  Rocket,
  Ticket,
  Trash2,
  Wallet,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { toast } from 'sonner'

import { organizerApi } from '../../api/endpoints'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { StatusBadge } from '../../components/StatusBadge'
import { Button, ButtonLink, Card, ErrorState, Field, Input, PageLoader, StatCard } from '../../components/ui'
import { useAsync } from '../../hooks/useAsync'
import { formatDateTime, formatMoney, takaToPaisa } from '../../lib/format'

async function loadEventManagementData(eventId) {
  // The public endpoint hides drafts, so the event comes from "my events".
  const [myEvents, report, promoCodes] = await Promise.all([
    organizerApi.myEvents(),
    organizerApi.report(eventId),
    organizerApi.listPromos(eventId),
  ])
  const event = myEvents.find((candidate) => candidate.id === Number(eventId))
  if (!event) throw new Error('Event not found')
  return { event, report, promoCodes }
}

function SeatBreakdownBar({ ticketType }) {
  const percentOf = (value) => `${(value / ticketType.total_quantity) * 100}%`
  return (
    <div className="flex h-2 overflow-hidden rounded-full bg-slate-100">
      <div className="bg-emerald-500" style={{ width: percentOf(ticketType.sold_quantity) }} title="Sold" />
      <div className="bg-amber-400" style={{ width: percentOf(ticketType.reserved_quantity) }} title="Reserved" />
    </div>
  )
}

function AddTicketTypeForm({ eventId, onAdded }) {
  const [form, setForm] = useState({ name: '', priceInTaka: '', quantity: '' })
  const [isSaving, setIsSaving] = useState(false)

  async function handleSubmit(formEvent) {
    formEvent.preventDefault()
    setIsSaving(true)
    try {
      await organizerApi.addTicketType(eventId, {
        name: form.name,
        price: takaToPaisa(form.priceInTaka),
        total_quantity: Number(form.quantity),
      })
      toast.success(`Ticket type "${form.name}" added.`)
      setForm({ name: '', priceInTaka: '', quantity: '' })
      onAdded()
    } catch (error) {
      toast.error(error.message)
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="grid grid-cols-2 items-end gap-3 border-t border-slate-100 p-6 sm:grid-cols-[1fr_1fr_1fr_auto]">
      <Field label="New tier name">
        <Input required maxLength={50} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Early Bird" />
      </Field>
      <Field label="Price (৳)">
        <Input type="number" required min={0} step="0.01" value={form.priceInTaka} onChange={(e) => setForm({ ...form, priceInTaka: e.target.value })} />
      </Field>
      <Field label="Seats">
        <Input type="number" required min={1} value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} />
      </Field>
      <Button type="submit" variant="secondary" isLoading={isSaving}>
        <Plus className="size-4" /> Add
      </Button>
    </form>
  )
}

function CreatePromoForm({ eventId, onCreated }) {
  const [form, setForm] = useState({ code: '', discountType: 'PERCENTAGE', discountValue: '', usageLimit: '', expiresAt: '' })
  const [isSaving, setIsSaving] = useState(false)
  const isPercentage = form.discountType === 'PERCENTAGE'

  async function handleSubmit(formEvent) {
    formEvent.preventDefault()
    setIsSaving(true)
    try {
      await organizerApi.createPromo(eventId, {
        code: form.code,
        discount_type: form.discountType,
        // Percent stays as-is; a fixed discount is entered in Taka and sent in paisa.
        discount_value: isPercentage ? Number(form.discountValue) : takaToPaisa(form.discountValue),
        usage_limit: Number(form.usageLimit),
        expires_at: form.expiresAt ? new Date(form.expiresAt).toISOString() : null,
      })
      toast.success(`Promo code ${form.code.toUpperCase()} created.`)
      setForm({ code: '', discountType: 'PERCENTAGE', discountValue: '', usageLimit: '', expiresAt: '' })
      onCreated()
    } catch (error) {
      toast.error(error.message)
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="grid gap-3 border-t border-slate-100 p-6 sm:grid-cols-2 lg:grid-cols-[1.2fr_1fr_0.8fr_0.8fr_1.2fr_auto] lg:items-end">
      <Field label="Code">
        <Input required pattern="[A-Za-z0-9_\-]{3,30}" title="3–30 letters, digits, - or _" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} placeholder="CONCERT20" />
      </Field>
      <Field label="Type">
        <select
          className="h-10 w-full rounded-xl border-0 bg-white px-3 text-sm ring-1 ring-slate-200 outline-none focus:ring-2 focus:ring-indigo-500"
          value={form.discountType}
          onChange={(e) => setForm({ ...form, discountType: e.target.value })}
        >
          <option value="PERCENTAGE">Percent off</option>
          <option value="FIXED">Fixed ৳ off</option>
        </select>
      </Field>
      <Field label={isPercentage ? 'Percent' : 'Amount (৳)'}>
        <Input type="number" required min={1} max={isPercentage ? 100 : undefined} step={isPercentage ? 1 : '0.01'} value={form.discountValue} onChange={(e) => setForm({ ...form, discountValue: e.target.value })} />
      </Field>
      <Field label="Usage limit">
        <Input type="number" required min={1} value={form.usageLimit} onChange={(e) => setForm({ ...form, usageLimit: e.target.value })} />
      </Field>
      <Field label="Expires (optional)">
        <Input type="datetime-local" value={form.expiresAt} onChange={(e) => setForm({ ...form, expiresAt: e.target.value })} />
      </Field>
      <Button type="submit" variant="secondary" isLoading={isSaving}>
        <Plus className="size-4" /> Create
      </Button>
    </form>
  )
}

export function ManageEventPage() {
  const { eventId } = useParams()
  const navigate = useNavigate()
  const { data, error, isLoading, reload } = useAsync(() => loadEventManagementData(eventId), [eventId])
  const [pendingAction, setPendingAction] = useState(null) // 'publish' | 'cancel' | 'delete'
  const [isActionRunning, setIsActionRunning] = useState(false)

  if (isLoading) return <PageLoader />
  if (error) return <ErrorState error={error} onRetry={reload} />

  const { event, report, promoCodes } = data
  const { revenue } = report
  const isCancelled = event.status === 'CANCELLED'

  const ACTIONS = {
    publish: {
      title: 'Publish this event?',
      description: 'It becomes visible to everyone and tickets go on sale immediately.',
      label: 'Publish',
      variant: 'primary',
      run: () => organizerApi.publishEvent(event.id),
      successMessage: 'Event published. Tickets are on sale!',
    },
    cancel: {
      title: 'Cancel this event?',
      description:
        'All paid bookings are refunded 100% automatically and pending reservations are cancelled. This cannot be undone.',
      label: 'Cancel event',
      variant: 'danger',
      run: () => organizerApi.cancelEvent(event.id),
      successMessage: 'Event cancelled and all customers refunded.',
    },
    delete: {
      title: 'Delete this draft?',
      description: 'The draft and its ticket types will be removed permanently.',
      label: 'Delete draft',
      variant: 'danger',
      run: () => organizerApi.deleteEvent(event.id),
      successMessage: 'Draft deleted.',
    },
  }

  async function runPendingAction() {
    const action = ACTIONS[pendingAction]
    setIsActionRunning(true)
    try {
      await action.run()
      toast.success(action.successMessage)
      setPendingAction(null)
      if (pendingAction === 'delete') navigate('/organizer')
      else reload()
    } catch (actionError) {
      toast.error(actionError.message)
    } finally {
      setIsActionRunning(false)
    }
  }

  async function togglePromo(promoCode) {
    try {
      await organizerApi.updatePromo(promoCode.id, { is_active: !promoCode.is_active })
      toast.success(`${promoCode.code} ${promoCode.is_active ? 'deactivated' : 'activated'}.`)
      reload()
    } catch (toggleError) {
      toast.error(toggleError.message)
    }
  }

  return (
    <div className="space-y-8">
      <Link to="/organizer" className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 hover:text-slate-900">
        <ArrowLeft className="size-4" /> Dashboard
      </Link>

      {/* Header */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <StatusBadge status={event.status} />
          <h1 className="mt-2 text-2xl font-bold tracking-tight sm:text-3xl">{event.title}</h1>
          <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-500">
            <span className="flex items-center gap-1.5">
              <CalendarDays className="size-4" /> {formatDateTime(event.starts_at)}
            </span>
            <span className="flex items-center gap-1.5">
              <MapPin className="size-4" /> {event.venue}
            </span>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {event.status === 'PUBLISHED' && (
            <ButtonLink to={`/events/${event.id}`} variant="secondary">
              <ExternalLink className="size-4" /> Public page
            </ButtonLink>
          )}
          {event.status === 'DRAFT' && (
            <>
              <Button onClick={() => setPendingAction('publish')}>
                <Rocket className="size-4" /> Publish
              </Button>
              <Button variant="secondary" onClick={() => setPendingAction('delete')}>
                <Trash2 className="size-4" /> Delete
              </Button>
            </>
          )}
          {event.status === 'PUBLISHED' && (
            <Button variant="danger" onClick={() => setPendingAction('cancel')}>
              <Ban className="size-4" /> Cancel event
            </Button>
          )}
        </div>
      </div>

      {/* Revenue */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Tickets sold" value={report.tickets_sold} hint={`${report.tickets_refunded} refunded`} icon={Ticket} />
        <StatCard label="Pending reservations" value={report.pending_bookings} hint={`${report.tickets_reserved} seats held`} icon={Hourglass} tone="amber" />
        <StatCard
          label="Retained revenue"
          value={formatMoney(revenue.retained_revenue)}
          hint={`Gross ${formatMoney(revenue.gross_revenue)} − refunds ${formatMoney(revenue.refunded_amount)}`}
          icon={Banknote}
          tone="sky"
        />
        <StatCard
          label="Your earnings"
          value={formatMoney(revenue.organizer_earnings)}
          hint={`After ${revenue.platform_fee_percent}% fee (${formatMoney(revenue.platform_fee)})`}
          icon={Wallet}
          tone="emerald"
        />
      </div>

      {/* Ticket types */}
      <Card className="overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <h2 className="font-semibold text-slate-900">Ticket types</h2>
          <div className="flex gap-4 text-xs text-slate-500">
            <span className="flex items-center gap-1.5"><span className="size-2 rounded-full bg-emerald-500" /> Sold</span>
            <span className="flex items-center gap-1.5"><span className="size-2 rounded-full bg-amber-400" /> Reserved</span>
            <span className="flex items-center gap-1.5"><span className="size-2 rounded-full bg-slate-200" /> Available</span>
          </div>
        </div>
        <div className="divide-y divide-slate-100">
          {report.ticket_types.map((ticketType) => (
            <div key={ticketType.ticket_type_id} className="grid items-center gap-3 px-6 py-4 sm:grid-cols-[1fr_2fr_auto]">
              <div>
                <p className="font-semibold text-slate-900">{ticketType.name}</p>
                <p className="text-sm text-slate-500">{formatMoney(ticketType.price)}</p>
              </div>
              <SeatBreakdownBar ticketType={ticketType} />
              <p className="text-sm text-slate-600 tabular-nums sm:text-right">
                <b className="text-emerald-700">{ticketType.sold_quantity}</b> sold ·{' '}
                <b className="text-amber-600">{ticketType.reserved_quantity}</b> held ·{' '}
                <b>{ticketType.available_quantity}</b> left / {ticketType.total_quantity}
              </p>
            </div>
          ))}
        </div>
        {!isCancelled && <AddTicketTypeForm eventId={event.id} onAdded={reload} />}
      </Card>

      {/* Promo codes */}
      <Card className="overflow-hidden">
        <div className="border-b border-slate-100 px-6 py-4">
          <h2 className="font-semibold text-slate-900">Promo codes</h2>
          <p className="text-xs text-slate-500">
            A use is held while a booking is pending, counted when paid, and returned if the booking expires. Refunds
            don't return the use.
          </p>
        </div>
        {promoCodes.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold tracking-wide text-slate-500 uppercase">
                <tr>
                  <th className="px-6 py-3">Code</th>
                  <th className="px-6 py-3">Discount</th>
                  <th className="px-6 py-3">Used</th>
                  <th className="px-6 py-3">Expires</th>
                  <th className="px-6 py-3 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {promoCodes.map((promoCode) => (
                  <tr key={promoCode.id}>
                    <td className="px-6 py-3 font-mono font-semibold">{promoCode.code}</td>
                    <td className="px-6 py-3">
                      <span className="inline-flex items-center gap-1">
                        {promoCode.discount_type === 'PERCENTAGE' ? (
                          <>
                            <Percent className="size-3.5" /> {promoCode.discount_value}% off
                          </>
                        ) : (
                          `${formatMoney(promoCode.discount_value)} off`
                        )}
                      </span>
                    </td>
                    <td className="px-6 py-3 tabular-nums">
                      {promoCode.redeemed_uses} paid
                      {promoCode.reserved_uses > 0 && ` + ${promoCode.reserved_uses} held`}
                      <span className="text-slate-400"> / {promoCode.usage_limit}</span>
                    </td>
                    <td className="px-6 py-3 text-slate-500">
                      {promoCode.expires_at ? formatDateTime(promoCode.expires_at) : 'Never'}
                    </td>
                    <td className="px-6 py-3 text-right">
                      <button
                        onClick={() => togglePromo(promoCode)}
                        className={`relative inline-flex h-6 w-11 items-center rounded-full transition ${
                          promoCode.is_active ? 'bg-emerald-500' : 'bg-slate-300'
                        }`}
                        title={promoCode.is_active ? 'Active: click to deactivate' : 'Inactive: click to activate'}
                      >
                        <span
                          className={`inline-block size-5 rounded-full bg-white shadow transition ${
                            promoCode.is_active ? 'translate-x-5' : 'translate-x-0.5'
                          }`}
                        />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {!isCancelled && <CreatePromoForm eventId={event.id} onCreated={reload} />}
      </Card>

      {pendingAction && (
        <ConfirmDialog
          isOpen
          title={ACTIONS[pendingAction].title}
          confirmLabel={ACTIONS[pendingAction].label}
          confirmVariant={ACTIONS[pendingAction].variant}
          isConfirming={isActionRunning}
          onConfirm={runPendingAction}
          onClose={() => setPendingAction(null)}
        >
          {ACTIONS[pendingAction].description}
        </ConfirmDialog>
      )}
    </div>
  )
}
