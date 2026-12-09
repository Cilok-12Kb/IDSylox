import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { ConfirmPasswordDialog } from '../components/ConfirmPasswordDialog'
import { ApiError, confirmHeader } from '../services/http'

afterEach(cleanup)

const open = (onConfirm: (p: string) => Promise<void>) =>
  render(<ConfirmPasswordDialog title="Delete" description="d" confirmLabel="Delete" onConfirm={onConfirm} onClose={() => undefined} />)

it('asks for the password with autocomplete=current-password and sends nothing until submitted', async () => {
  const onConfirm = vi.fn(() => Promise.resolve())
  open(onConfirm)
  const input = screen.getByLabelText('Confirm your password') as HTMLInputElement
  expect(input.type).toBe('password')
  expect(input.autocomplete).toBe('current-password')
  expect((screen.getByRole('button', { name: 'Delete' }) as HTMLButtonElement).disabled).toBe(true)
  expect(onConfirm).not.toHaveBeenCalled()
  fireEvent.change(input, { target: { value: 'secret-pass' } })
  fireEvent.click(screen.getByRole('button', { name: 'Delete' }))
  await waitFor(() => expect(onConfirm).toHaveBeenCalledWith('secret-pass'))
})

it('shows the server error, clears the field and stays open on a wrong password', async () => {
  open(() => Promise.reject(new ApiError(403, 'Password confirmation failed')))
  const input = screen.getByLabelText('Confirm your password') as HTMLInputElement
  fireEvent.change(input, { target: { value: 'nope' } })
  fireEvent.click(screen.getByRole('button', { name: 'Delete' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Password confirmation failed')
  expect(input.value).toBe('')
})

it('builds the confirmation header', () => {
  expect(confirmHeader('pw')).toEqual({ 'X-Confirm-Password': 'pw' })
})
