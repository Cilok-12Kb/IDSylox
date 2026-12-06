import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // Tests always run against the local mocks, whatever Frontend/.env says.
  test: { env: { VITE_USE_MOCK: 'true' } },
})
