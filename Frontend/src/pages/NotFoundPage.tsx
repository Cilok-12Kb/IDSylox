import { Link } from 'react-router-dom'
import { EmptyState } from '../components/ui'

export function NotFoundPage() {
  return (
    <EmptyState
      title="Page not found"
      hint="The page you requested does not exist."
      action={<Link to="/" className="inline-flex min-h-11 items-center text-accent hover:underline">Back to dashboard</Link>}
    />
  )
}
