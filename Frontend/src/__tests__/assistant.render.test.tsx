import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it } from 'vitest'
import { AssistantPage } from '../pages/AssistantPage'

Element.prototype.scrollIntoView = () => {}
afterEach(cleanup)

it('renders /assistant, sends a message and streams the reply', async () => {
  render(<MemoryRouter initialEntries={['/assistant']}><AssistantPage /></MemoryRouter>)
  expect(screen.getByText('AI Assistant')).toBeTruthy()
  const sel = screen.getByLabelText(/Alert context/) as HTMLSelectElement
  await waitFor(() => expect(sel.options.length).toBeGreaterThan(1))
  fireEvent.change(sel, { target: { value: sel.options[1].value } })
  const chip = await screen.findByText('Langkah mitigasi')
  await waitFor(() => expect((chip as HTMLButtonElement).disabled).toBe(false), { timeout: 5000 })
  fireEvent.click(chip)
  await waitFor(() => expect(screen.getByRole('heading', { name: /Langkah Mitigasi/ })).toBeTruthy(), { timeout: 10000 })
}, 20000)



