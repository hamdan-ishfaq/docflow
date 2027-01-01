import { defineConfig, devices } from '@playwright/test'

const port = 3123
// Use a browser that is already on the machine, if one is named.
const executablePath = process.env.CHROMIUM_PATH

export default defineConfig({
  testDir: 'tests/e2e',
  workers: 2,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: `http://localhost:${port}`,
    trace: 'retain-on-failure',
    launchOptions: executablePath ? { executablePath } : {},
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    {
      name: 'phone',
      use: { ...devices['Desktop Chrome'], viewport: { width: 375, height: 740 }, hasTouch: true },
    },
  ],
  webServer: {
    command: `npx next start -p ${port}`,
    url: `http://localhost:${port}`,
    reuseExistingServer: false,
    // Empty values win over .env files: tests never call a real model or database.
    env: {
      GROQ_API_KEY: '',
      GROQ_MODEL: '',
      DATABASE_URL: '',
      NEXT_TELEMETRY_DISABLED: '1',
      DOCFLOW_MCP_TOKEN: 'e2e-token-0123456789',
    },
    timeout: 60_000,
  },
})
