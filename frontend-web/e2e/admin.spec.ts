/**
 * E2E: Admin pages — system health, user list, and access control.
 *
 * Admin tests use the admin auth state saved by global-setup.ts.
 * The non-admin access control test uses the regular user state.
 */

import { test, expect } from './fixtures'
import * as path from 'path'

const ADMIN_AUTH = path.join(__dirname, '.auth', 'admin.json')
const USER_AUTH = path.join(__dirname, '.auth', 'user.json')

// ── Admin user tests ──────────────────────────────────────────────────────────

test.describe('Admin Pages (as admin)', () => {
  test.use({ storageState: ADMIN_AUTH })

  test('admin sees System Health link in sidebar', async ({ page }) => {
    await page.goto('/dashboard')
    const healthLink = page
      .getByRole('link', { name: /system health|health/i })
      .first()
    await expect(healthLink).toBeVisible({ timeout: 8_000 })
  })

  test('admin system health page loads', async ({ page }) => {
    await page.goto('/admin/system')
    // Should not redirect to login or show 404.
    await expect(page).not.toHaveURL(/login/)
    await expect(page.getByText(/404|not found/i)).not.toBeVisible()
  })

  test('system health page shows service statuses', async ({ page }) => {
    await page.goto('/admin/system')
    await page.waitForLoadState('networkidle')

    // At least one of the expected services should appear.
    const serviceLabels = [/postgres|database/i, /redis/i, /celery|worker/i, /mongodb/i]
    let found = false
    for (const label of serviceLabels) {
      if (await page.getByText(label).isVisible()) {
        found = true
        break
      }
    }
    // If none match, look for any health indicator.
    if (!found) {
      const status = page.locator('[class*=health],[class*=status],[class*=service]')
      found = (await status.count()) > 0
    }
    expect(found).toBeTruthy()
  })

  test('admin users page loads', async ({ page }) => {
    await page.goto('/admin/users')
    await expect(page).not.toHaveURL(/login/)
    await expect(page.getByText(/500|something went wrong/i)).not.toBeVisible()
  })

  test('admin users page shows user list', async ({ page }) => {
    await page.goto('/admin/users')
    await page.waitForLoadState('networkidle')

    const table = page.locator('table,tbody,[class*=user-list],[data-testid*=users]')
    const hasTable = (await table.count()) > 0
    const hasCards = (await page.locator('[class*=card],[class*=user-item]').count()) > 0
    const hasEmpty = await page.getByText(/no users/i).isVisible()
    expect(hasTable || hasCards || hasEmpty).toBeTruthy()
  })

  test('admin pipelines page loads', async ({ page }) => {
    await page.goto('/admin/pipelines')
    await expect(page).not.toHaveURL(/login/)
    await expect(page.getByText(/500|something went wrong/i)).not.toBeVisible()
  })

  test('admin usage page loads', async ({ page }) => {
    await page.goto('/admin/usage')
    await expect(page).not.toHaveURL(/login/)
    await expect(page.getByText(/500|something went wrong/i)).not.toBeVisible()
  })

  test('admin sidebar shows admin-specific links', async ({ page }) => {
    await page.goto('/dashboard')
    const adminLinks = [/users|admin users/i, /system health|health/i, /pipelines/i, /usage/i]
    let found = 0
    for (const pattern of adminLinks) {
      const link = page.getByRole('link', { name: pattern }).first()
      if (await link.isVisible()) {
        found++
      }
    }
    // Admin should see at least 1 admin-specific link.
    expect(found).toBeGreaterThanOrEqual(1)
  })
})

// ── Regular user access control tests ────────────────────────────────────────

test.describe('Admin Pages (as regular user)', () => {
  test.use({ storageState: USER_AUTH })

  test('regular user cannot access /admin/users', async ({ page }) => {
    await page.goto('/admin/users')
    await page.waitForLoadState('networkidle')
    // Should either redirect to dashboard/login, or show a 403 page.
    const url = page.url()
    const redirectedAway = !url.includes('/admin/users')
    const shows403 = await page.getByText(/403|forbidden|access denied|not authorized/i).isVisible()
    expect(redirectedAway || shows403).toBeTruthy()
  })

  test('regular user cannot access /admin/system', async ({ page }) => {
    await page.goto('/admin/system')
    await page.waitForLoadState('networkidle')
    const url = page.url()
    const redirectedAway = !url.includes('/admin/system')
    const shows403 = await page.getByText(/403|forbidden|access denied|not authorized/i).isVisible()
    expect(redirectedAway || shows403).toBeTruthy()
  })

  test('regular user does not see admin links in sidebar', async ({ page }) => {
    await page.goto('/dashboard')
    // System Health link should not appear for regular users.
    const systemHealthLink = page.getByRole('link', { name: /system health/i })
    // Soft check: either not visible or not present.
    const isVisible = await systemHealthLink.isVisible()
    expect(isVisible).toBeFalsy()
  })
})
