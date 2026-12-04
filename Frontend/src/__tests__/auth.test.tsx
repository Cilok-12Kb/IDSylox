import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, expect, it } from 'vitest'
import { AuthProvider } from '../auth/AuthProvider'
import { ProtectedRoute } from '../auth/ProtectedRoute'
import { LoginPage } from '../pages/LoginPage'

beforeEach(() => sessionStorage.clear())
afterEach(cleanup)

function renderApp(path: string) {
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<ProtectedRoute />}>
            <Route path="/alerts" element={<p>Alerts secret page</p>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </AuthProvider>,
  )
}

const fill = (email: string, password: string) => {
  fireEvent.change(screen.getByLabelText('Email'), { target: { value: email } })
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: password } })
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
}

it('redirects a protected route to /login when signed out', async () => {
  renderApp('/alerts')
  expect(await screen.findByText('Sign in to IDSylox')).toBeTruthy()
  expect(screen.queryByText('Alerts secret page')).toBeNull()
})

it('mock login succeeds and returns to the requested page', async () => {
  renderApp('/alerts')
  await screen.findByText('Sign in to IDSylox')
  fill('analyst@lab.local', 'password123')
  expect(await screen.findByText('Alerts secret page', {}, { timeout: 3000 })).toBeTruthy()
})

it('shows a generic error for "wrongpassword"', async () => {
  renderApp('/login')
  await screen.findByText('Sign in to IDSylox')
  fill('analyst@lab.local', 'wrongpassword')
  await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('Invalid email or password'), { timeout: 3000 })
})
