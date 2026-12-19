import { defineConfig } from '@playwright/test'

const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  use: { baseURL: 'http://127.0.0.1:5173', launchOptions: executablePath ? { executablePath } : {} },
  webServer: { command: 'npm run dev', url: 'http://127.0.0.1:5173', timeout: 30_000, reuseExistingServer: true },
})
