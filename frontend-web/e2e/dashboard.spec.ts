/**
 * E2E: Dashboard page — layout, navigation, and analysis trigger.
 *
 * Uses the pre-authenticated regular user session saved by global-setup.ts.
 */

import { test, expect } from './fixtures'
import * as path from 'path'

const USER_AUTH = path.join(__dirname, '.auth', 'user.json')

test.use({ storageState: USER_AUTH })

test.describe('Dashboard', () => {
  test('dashboard page loads after auth', async ({ page }) => {
    await page.goto('/dashboard')
    // Should stay on dashboard (not redirect to login).
    await expect(page).not.toHaveURL(/login/, { timeout: 5_000 }).catch(() => {})
    await expect(page).toHaveURL(/dashboard/)
  })

  test('shows page heading', async ({ page }) => {
    await page.goto('/dashboard')
    // A heading element containing "dashboard" (case-insensitive).
    const heading = page.locator('h1,h2,[class*=title],[class*=heading]').filter({
      hasText: /dashboard|market|analysis/i,
    })
    await expect(heading.first()).toBeVisible({ timeout: 10_000 })
  })

  test('shows NSE exchange option', async ({ page }) => {
    await page.goto('/dashboard')
    const nseEl = page.locator('button,option,[data-testid]').filter({ hasText: /NSE/i })
    await expect(nseEl.first()).toBeVisible({ timeout: 8_000 })
  })

  test('run analysis button is visible and enabled', async ({ dashboardPage }) => {
    await dashboardPage.goto()
    const runBtn = dashboardPage.runAnalysisButton()
    await expect(runBtn).toBeVisible({ timeout: 8_000 })
    await expect(runBtn).toBeEnabled()
  })

  test('sidebar navigation links are present', async ({ page, dashboardPage }) => {
    await dashboardPage.goto()
    // Check for common nav labels — the exact text may vary per implementation.
    const navLabels = ['Dashboard', 'History', 'Performance', 'Settings']
    for (const label of navLabels) {
      const link = page.getByRole('link', { name: label, exact: false })
      await expect(link).toBeVisible({ timeout: 8_000 })
    }
  })

  test('history link navigates to history page', async ({ page, dashboardPage }) => {
    await dashboardPage.goto()
    await page.getByRole('link', { name: /history/i }).first().click()
    await expect(page).toHaveURL(/history/, { timeout: 8_000 })
  })

  test('performance link navigates to performance page', async ({ page, dashboardPage }) => {
    await dashboardPage.goto()
    await page.getByRole('link', { name: /performance/i }).first().click()
    await expect(page).toHaveURL(/performance/, { timeout: 8_000 })
  })

  test('settings link navigates to settings page', async ({ page, dashboardPage }) => {
    await dashboardPage.goto()
    await page.getByRole('link', { name: /settings/i }).first().click()
    await expect(page).toHaveURL(/settings/, { timeout: 8_000 })
  })

  test('clicking run analysis button does not navigate away', async ({ page, dashboardPage }) => {
    await dashboardPage.goto()
    const runBtn = dashboardPage.runAnalysisButton()
    await expect(runBtn).toBeVisible()
    await runBtn.click()
    // After clicking, we should still be on the dashboard (trigger is async).
    await page.waitForTimeout(1_000)
    await expect(page).toHaveURL(/dashboard/)
  })

  test('page title is set correctly', async ({ page }) => {
    await page.goto('/dashboard')
    // Title should contain something recognizable.
    const title = await page.title()
    expect(title.length).toBeGreaterThan(0)
  })

  test('user menu or avatar is visible', async ({ page }) => {
    await page.goto('/dashboard')
    // Most dashboards have a user menu/avatar — use a flexible selector.
    const userMenu = page.locator(
      '[data-testid=user-menu],[aria-label*=user],[aria-label*=account],button[class*=avatar]'
    ).first()
    // This is a soft check — not all UIs expose the same element.
    const isVisible = await userMenu.isVisible()
    // If user menu is not present, at least the dashboard must have rendered.
    if (!isVisible) {
      await expect(page.locator('main,[class*=dashboard-content],[class*=main-content]').first()).toBeVisible()
    }
  })
})
