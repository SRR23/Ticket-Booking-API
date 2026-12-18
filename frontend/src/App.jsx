import { Compass } from 'lucide-react'
import { Route, Routes } from 'react-router-dom'

import { Layout } from './components/Layout'
import { ProtectedRoute } from './components/ProtectedRoute'
import { ButtonLink, EmptyState } from './components/ui'
import { LoginPage, RegisterPage } from './pages/AuthPages'
import { BookingDetailPage } from './pages/BookingDetailPage'
import { BookingsPage } from './pages/BookingsPage'
import { EventDetailPage } from './pages/EventDetailPage'
import { EventsPage } from './pages/EventsPage'
import { CreateEventPage } from './pages/organizer/CreateEventPage'
import { DashboardPage } from './pages/organizer/DashboardPage'
import { ManageEventPage } from './pages/organizer/ManageEventPage'

const CUSTOMER_ONLY = ['CUSTOMER']
const EVENT_MANAGERS = ['ORGANIZER', 'ADMIN']

function NotFoundPage() {
  return (
    <EmptyState
      icon={Compass}
      title="Page not found"
      description="The page you're looking for doesn't exist."
      action={<ButtonLink to="/">Back to events</ButtonLink>}
    />
  )
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<EventsPage />} />
        <Route path="events/:eventId" element={<EventDetailPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="register" element={<RegisterPage />} />

        <Route
          path="bookings"
          element={
            <ProtectedRoute allowedRoles={CUSTOMER_ONLY}>
              <BookingsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="bookings/:bookingId"
          element={
            <ProtectedRoute allowedRoles={CUSTOMER_ONLY}>
              <BookingDetailPage />
            </ProtectedRoute>
          }
        />

        <Route
          path="organizer"
          element={
            <ProtectedRoute allowedRoles={EVENT_MANAGERS}>
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="organizer/events/new"
          element={
            <ProtectedRoute allowedRoles={EVENT_MANAGERS}>
              <CreateEventPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="organizer/events/:eventId"
          element={
            <ProtectedRoute allowedRoles={EVENT_MANAGERS}>
              <ManageEventPage />
            </ProtectedRoute>
          }
        />

        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
