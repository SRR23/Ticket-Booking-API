/**
 * Which roles may open which areas of the app. Used by the router (ProtectedRoute)
 * and by the login page, so a `?next=` path is only followed if the new user can open it.
 */
export const CUSTOMER_ONLY = ['CUSTOMER']
export const EVENT_MANAGERS = ['ORGANIZER', 'ADMIN']

// Path prefix -> roles allowed. Paths not listed here are public.
const RESTRICTED_AREAS = [
  { pathPrefix: '/bookings', allowedRoles: CUSTOMER_ONLY },
  { pathPrefix: '/organizer', allowedRoles: EVENT_MANAGERS },
]

export function canRoleAccessPath(role, path) {
  const restrictedArea = RESTRICTED_AREAS.find(
    ({ pathPrefix }) => path === pathPrefix || path.startsWith(`${pathPrefix}/`),
  )
  return !restrictedArea || restrictedArea.allowedRoles.includes(role)
}
