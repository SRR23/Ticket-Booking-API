import { Navigate, useLocation } from 'react-router-dom'

import { useAuth } from '../context/AuthContext'
import { EmptyState, PageLoader } from './ui'
import { ShieldAlert } from 'lucide-react'

/**
 * UX guard only: hides pages from the wrong users. Real security is the
 * backend, which checks the role and ownership on every request.
 */
export function ProtectedRoute({ allowedRoles, children }) {
  const { currentUser, isCheckingSession, didLogOutDeliberately } = useAuth()
  const location = useLocation()

  if (isCheckingSession) return <PageLoader />
  if (!currentUser) {
    // Clicked "Log out": go home. Otherwise (not logged in / session expired): log in, then come back here.
    if (didLogOutDeliberately) return <Navigate to="/" replace />
    return <Navigate to={`/login?next=${encodeURIComponent(location.pathname)}`} replace />
  }
  if (allowedRoles && !allowedRoles.includes(currentUser.role)) {
    return (
      <EmptyState
        icon={ShieldAlert}
        title="Not available for your account"
        description={`This page is for ${allowedRoles.join(' / ').toLowerCase()} accounts.`}
      />
    )
  }
  return children
}
