import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from './context'

/** Guards nested routes. While the session check runs the splash/overlay is shown, so render nothing. */
export function ProtectedRoute() {
  const { status } = useAuth()
  const location = useLocation()
  if (status === 'checking') return null
  if (status === 'anonymous') return <Navigate to="/login" replace state={{ from: location }} />
  return <Outlet />
}
