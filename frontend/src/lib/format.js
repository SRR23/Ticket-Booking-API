/**
 * The API stores money as integers in paisa (1 Taka = 100 paisa).
 * Convert only for display / input, never for calculations sent to the server.
 */
export function formatMoney(amountInPaisa) {
  const taka = (amountInPaisa ?? 0) / 100
  return `৳${taka.toLocaleString('en-US', { maximumFractionDigits: 2 })}`
}

export function takaToPaisa(taka) {
  return Math.round(Number(taka) * 100)
}

export function formatDateTime(isoString) {
  return new Date(isoString).toLocaleString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function formatTime(isoString) {
  return new Date(isoString).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
}

export function dateParts(isoString) {
  const date = new Date(isoString)
  return {
    day: date.toLocaleDateString('en-US', { day: '2-digit' }),
    month: date.toLocaleDateString('en-US', { month: 'short' }).toUpperCase(),
    weekday: date.toLocaleDateString('en-US', { weekday: 'long' }),
  }
}

export function formatCountdown(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
}

/** Deterministic gradient per event so cards look distinct without images. */
const EVENT_GRADIENTS = [
  'from-indigo-500 via-violet-500 to-fuchsia-500',
  'from-sky-500 via-blue-500 to-indigo-600',
  'from-rose-500 via-pink-500 to-orange-400',
  'from-emerald-500 via-teal-500 to-cyan-500',
  'from-amber-500 via-orange-500 to-rose-500',
  'from-violet-600 via-purple-500 to-pink-500',
]

export function eventGradient(eventId) {
  return EVENT_GRADIENTS[eventId % EVENT_GRADIENTS.length]
}
