import { ArrowLeft, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'

import { organizerApi } from '../../api/endpoints'
import { Button, Card, Field, Input, PageHeader, Textarea } from '../../components/ui'
import { takaToPaisa } from '../../lib/format'

const DEFAULT_TICKET_TYPES = [
  { name: 'VIP', priceInTaka: '2500', quantity: '20' },
  { name: 'Regular', priceInTaka: '800', quantity: '80' },
]

export function CreateEventPage() {
  const navigate = useNavigate()
  const [details, setDetails] = useState({ title: '', venue: '', startsAt: '', description: '' })
  const [ticketTypes, setTicketTypes] = useState(DEFAULT_TICKET_TYPES)
  const [shouldPublish, setShouldPublish] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const updateDetail = (fieldName) => (changeEvent) =>
    setDetails((previous) => ({ ...previous, [fieldName]: changeEvent.target.value }))

  function updateTicketType(index, fieldName, value) {
    setTicketTypes((previous) =>
      previous.map((ticketType, position) => (position === index ? { ...ticketType, [fieldName]: value } : ticketType)),
    )
  }

  async function handleSubmit(formEvent) {
    formEvent.preventDefault()
    setIsSubmitting(true)
    try {
      const event = await organizerApi.createEvent({
        title: details.title,
        venue: details.venue,
        description: details.description,
        // datetime-local has no timezone; Date() reads it as local time and toISOString converts to UTC.
        starts_at: new Date(details.startsAt).toISOString(),
        ticket_types: ticketTypes.map((ticketType) => ({
          name: ticketType.name,
          price: takaToPaisa(ticketType.priceInTaka),
          total_quantity: Number(ticketType.quantity),
        })),
      })
      if (shouldPublish) await organizerApi.publishEvent(event.id)
      toast.success(shouldPublish ? 'Event published!' : 'Draft saved.')
      navigate(`/organizer/events/${event.id}`)
    } catch (error) {
      toast.error(error.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <Link
        to="/organizer"
        className="mb-6 inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 hover:text-slate-900"
      >
        <ArrowLeft className="size-4" /> Dashboard
      </Link>
      <PageHeader title="Create an event" description="Set up the details and ticket tiers. You can add promo codes next." />

      <form onSubmit={handleSubmit} className="space-y-6">
        <Card className="space-y-4 p-6">
          <h2 className="font-semibold text-slate-900">Event details</h2>
          <Field label="Title">
            <Input required minLength={3} maxLength={200} value={details.title} onChange={updateDetail('title')} placeholder="Dhaka Winter Concert" />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Venue">
              <Input required minLength={2} value={details.venue} onChange={updateDetail('venue')} placeholder="Bashundhara Convention Hall" />
            </Field>
            <Field label="Starts at">
              <Input type="datetime-local" required value={details.startsAt} onChange={updateDetail('startsAt')} />
            </Field>
          </div>
          <Field label="Description">
            <Textarea rows={4} maxLength={5000} value={details.description} onChange={updateDetail('description')} />
          </Field>
        </Card>

        <Card className="space-y-4 p-6">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-slate-900">Ticket types</h2>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => setTicketTypes((previous) => [...previous, { name: '', priceInTaka: '', quantity: '' }])}
            >
              <Plus className="size-4" /> Add tier
            </Button>
          </div>
          {ticketTypes.map((ticketType, index) => (
            <div key={index} className="grid grid-cols-[1fr_1fr_1fr_auto] items-end gap-3">
              <Field label="Name">
                <Input required maxLength={50} value={ticketType.name} onChange={(e) => updateTicketType(index, 'name', e.target.value)} />
              </Field>
              <Field label="Price (৳)">
                <Input type="number" required min={0} step="0.01" value={ticketType.priceInTaka} onChange={(e) => updateTicketType(index, 'priceInTaka', e.target.value)} />
              </Field>
              <Field label="Seats">
                <Input type="number" required min={1} value={ticketType.quantity} onChange={(e) => updateTicketType(index, 'quantity', e.target.value)} />
              </Field>
              <Button
                type="button"
                variant="ghost"
                onClick={() => setTicketTypes((previous) => previous.filter((_, position) => position !== index))}
                disabled={ticketTypes.length === 1}
                aria-label="Remove tier"
              >
                <Trash2 className="size-4" />
              </Button>
            </div>
          ))}
        </Card>

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-between">
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              className="size-4 rounded accent-indigo-600"
              checked={shouldPublish}
              onChange={(e) => setShouldPublish(e.target.checked)}
            />
            Publish immediately (otherwise saved as draft)
          </label>
          <Button type="submit" size="lg" isLoading={isSubmitting}>
            {shouldPublish ? 'Create & publish' : 'Save draft'}
          </Button>
        </div>
      </form>
    </div>
  )
}
