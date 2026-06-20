/**
 * Playwright global setup — pre-authenticates test users and saves their
 * browser storage state so individual test files can reuse the session
 * without re-logging-in on every test.
 *
 * Outputs:
 *   e2e/.auth/user.json   — regular user session
 *   e2e/.auth/admin.json  — admin user session
 *
 * Credentials are read from environment variables so CI secrets can be
 * injected without hard-coding values in source.
 */

import { chromium, FullConfig } from '@playwright/test'
import * as fs from 'fs'
import * as path from 'path'

async function globalSetup(config: FullConfig): Promise<void> {
  // Ensure the .auth directory exists.
  const authDir = path.join(__dirname, '.auth')
  if (!fs.existsSync(authDir)) {
    fs.mkdirSync(authDir, { recursive: true })
  }

  const baseURL =
    config.projects[0]?.use?.baseURL ??
    process.env.PLAYWRIGHT_BASE_URL ??
    'http://localhost:3000'

  const browser = await chromium.launch()

  // ── Regular user ──────────────────────────────────────────────────────────
  const userPage = await browser.newPage()
  try {
    await userPage.goto(`${baseURL}/login`)

    await userPage.fill('[name=email]', process.env.TEST_USER_EMAIL ?? 'testuser@example.com')
    await userPage.fill('[name=password]', process.env.TEST_USER_PASSWORD ?? 'testpassword123')
    await userPage.click('button[type=submit]')

    // Wait for either dashboard URL or a success indicator.
    await userPage
      .waitForURL('**/dashboard', { timeout: 15_000 })
      .catch(() => {
        // If the URL never changed, the login likely failed — log and continue
        // so other tests that don't need auth can still run.
        console.warn(
          '[global-setup] Regular user login timed out — e2e/.auth/user.json will not be saved.'
        )
      })

    if (userPage.url().includes('/dashboard')) {
      await userPage.context().storageState({ path: path.join(authDir, 'user.json') })
      console.log('[global-setup] Regular user session saved.')
    }
  } finally {
    await userPage.close()
  }

  // ── Admin user ────────────────────────────────────────────────────────────
  const adminPage = await browser.newPage()
  try {
    await adminPage.goto(`${baseURL}/login`)

    await adminPage.fill('[name=email]', process.env.TEST_ADMIN_EMAIL ?? 'admin@example.com')
    await adminPage.fill('[name=password]', process.env.TEST_ADMIN_PASSWORD ?? 'adminpassword123')
    await adminPage.click('button[type=submit]')

    await adminPage
      .waitForURL('**/dashboard', { timeout: 15_000 })
      .catch(() => {
        console.warn(
          '[global-setup] Admin user login timed out — e2e/.auth/admin.json will not be saved.'
        )
      })

    if (adminPage.url().includes('/dashboard')) {
      await adminPage.context().storageState({ path: path.join(authDir, 'admin.json') })
      console.log('[global-setup] Admin user session saved.')
    }
  } finally {
    await adminPage.close()
  }

  await browser.close()
}

export default globalSetup
