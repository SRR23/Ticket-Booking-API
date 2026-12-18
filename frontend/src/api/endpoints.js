/** One function per backend endpoint, grouped by feature. */
import { apiRequest } from './client'

export const authApi = {
  register: (data) => apiRequest('/auth/register', { method: 'POST', body: data, auth: false }),
  // OAuth2 password flow expects form fields "username" and "password".
  login: (email, password) =>
    apiRequest('/auth/login', { method: 'POST', form: { username: email, password }, auth: false }),
  me: () => apiRequest('/auth/me'),
}

export const eventsApi = {
  list: () => apiRequest('/events?limit=100', { auth: false }),
  get: (eventId) => apiRequest(`/events/${eventId}`, { auth: false }),
}

export const bookingsApi = {
  create: (data) => apiRequest('/bookings', { method: 'POST', body: data }),
  mine: () => apiRequest('/bookings/me'),
  get: (bookingId) => apiRequest(`/bookings/${bookingId}`),
  pay: (bookingId, simulateSuccess = true) =>
    apiRequest(`/bookings/${bookingId}/pay`, {
      method: 'POST',
      body: { payment_method: 'MOCK_CARD', simulate_success: simulateSuccess },
    }),
  cancel: (bookingId) => apiRequest(`/bookings/${bookingId}/cancel`, { method: 'POST' }),
  refundQuote: (bookingId) => apiRequest(`/bookings/${bookingId}/refund-quote`),
  refund: (bookingId) => apiRequest(`/bookings/${bookingId}/refund`, { method: 'POST' }),
}

export const promoApi = {
  preview: (data) => apiRequest('/promo-codes/preview', { method: 'POST', body: data }),
}

export const organizerApi = {
  myEvents: () => apiRequest('/organizer/events'),
  dashboard: () => apiRequest('/organizer/dashboard'),
  report: (eventId) => apiRequest(`/organizer/events/${eventId}/report`),
  createEvent: (data) => apiRequest('/events', { method: 'POST', body: data }),
  publishEvent: (eventId) => apiRequest(`/events/${eventId}/publish`, { method: 'POST' }),
  cancelEvent: (eventId) => apiRequest(`/events/${eventId}/cancel`, { method: 'POST' }),
  deleteEvent: (eventId) => apiRequest(`/events/${eventId}`, { method: 'DELETE' }),
  addTicketType: (eventId, data) =>
    apiRequest(`/events/${eventId}/ticket-types`, { method: 'POST', body: data }),
  listPromos: (eventId) => apiRequest(`/events/${eventId}/promo-codes`),
  createPromo: (eventId, data) =>
    apiRequest(`/events/${eventId}/promo-codes`, { method: 'POST', body: data }),
  updatePromo: (promoId, data) => apiRequest(`/promo-codes/${promoId}`, { method: 'PATCH', body: data }),
}
