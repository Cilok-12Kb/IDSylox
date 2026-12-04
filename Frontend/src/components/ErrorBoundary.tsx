import { Component, type ErrorInfo, type ReactNode } from 'react'

interface Props {
  children: ReactNode
  /** Changing this value (e.g. the route) clears a previous error. */
  resetKey?: string
}

interface State {
  error: Error | null
}

/** Keeps a crashing page from blanking the whole app shell. */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Page crashed:', error, info.componentStack)
  }

  componentDidUpdate(prev: Props) {
    if (this.state.error && prev.resetKey !== this.props.resetKey) this.setState({ error: null })
  }

  render() {
    const { error } = this.state
    if (!error) return this.props.children
    return (
      <div role="alert" className="glass-1 space-y-3 p-6">
        <h2 className="font-display text-lg font-semibold text-fg">Terjadi kesalahan pada halaman ini</h2>
        <p className="num break-words text-sm text-muted">{error.message || 'Unknown error'}</p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="min-h-11 rounded-ctl bg-accent px-4 text-accent-fg"
        >
          Muat ulang
        </button>
      </div>
    )
  }
}
