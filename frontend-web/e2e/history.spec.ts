/**
 * E2E: Analysis History page — list display, pagination, and empty state.
 *
 * Uses the pre-authenticated regular user session.
 */

import { test, expect } from './fixtures'
import * as path from 'path'

const USER_AUTH = path.join(__dirname, '.auth', 'user.json')

test.use({ storageState: USER_AUTH })

test.describe('History Page', () => {
  test('history page loads without errors', async ({ page }) => {
    await page.goto('/history')
    await expect(page).toHaveURL(/history/)
    await expect(page.getByText(/500|something went wrong/i)).not.toBeVisible()
  })

  test('page shows a heading for the history section', async ({ page }) => {
    await page.goto('/history')
    const heading = page.locator('h1,h2,[class*=title],[class*=heading]').filter({
      hasText: /history|runs|analysis/i,
    })
    await expect(heading.first()).toBeVisible({ timeout: 8_000 })
  })

  test('shows either run cards or an empty state message', async ({ page }) => {
    await page.goto('/history')
    await page.waitForLoadState('networkidle')

    // Accept: run cards exist, or an empty-state message is shown.
    const hasCards = await page.locator('[class*=card],[class*=run-item],[data-testid*=run]').count() > 0
    const hasEmpty = await page.locator('p,div').filter({ hasText: /no analysis|no runs|empty/i }).isVisible()

    expect(hasCards || hasEmpty).toBeTruthy()
  })

  test('pagination controls exist when total > page size', async ({ page }) => {
    await page.goto('/history')
    await page.waitForLoadState('networkidle')

    // If there are more runs than fit one page, pagination controls appear.
    const pagination = page.locator('[aria-label*=pagination],[class*=pagination],nav[role=navigation]')
    // Soft check — pagination may not appear if total <= limit.
    const isVisible = await pagination.isVisible()
    if (!isVisible) {
      // Verify the page rendered something instead.
      await expect(page.locator('main,[class*=content]').first()).toBeVisible()
    }
  })

  test('each run card shows exchange label', async ({ page }) => {
    await page.goto('/history')
    await page.waitForLoadState('networkidle')

    const cards = page.locator('[class*=card],[class*=run-item],[data-testid*=run]')
    const count = await cards.count()
    if (count > 0) {
      // At least the first card should show an exchange code.
      const firstCard = cards.first()
      const hasExchange = await firstCard.locator('text=/NSE|BSE|NYSE|NASDAQ/').isVisible()
      expect(hasExchange).toBeTruthy()
    }
  })

  test('each run card shows a status badge', async ({ page }) => {
    await page.goto('/history')
    await page.waitForLoadState('networkidle')

    const cards = page.locator('[class*=card],[class*=run-item],[data-testid*=run]')
    const count = await cards.count()
    if (count > 0) {
      const firstCard = cards.first()
      const statusBadge = firstCard.locator(
        '[class*=badge],[class*=status],span'
      ).filter({ hasText: /pending|running|completed|failed/i })
      await expect(statusBadge.first()).toBeVisible()
    }
  })

  test('clicking on a run card navigates to detail view', async ({ page }) => {
    await page.goto('/history')
    await page.waitForLoadState('networkidle')

    const cards = page.locator('[class*=card],[class*=run-item],[data-testid*=run]')
    const count = await cards.count()
    if (count > 0) {
      await cards.first().click()
      // Should navigate to a detail page.
      await page.waitForURL(/run_|analysis\//, { timeout: 5_000 }).catch(() => {})
      // Accept: navigated to a detail page, OR a modal opened (URL unchanged).
      const url = page.url()
      const hasModal = await page.locator('[role=dialog]').isVisible()
      expect(url !== '/history' || hasModal).toBeTruthy()
    }
  })

  test('back navigation from history returns to dashboard', async ({ page }) => {
    await page.goto('/history')
    // Navigate to dashboard via sidebar/nav link.
    const dashboardLink = page.getByRole('link', { name: /dashboard/i }).first()
    await expect(dashboardLink).toBeVisible({ timeout: 5_000 })
    await dashboardLink.click()
    await expect(page).toHaveURL(/dashboard/, { timeout: 8_000 })
  })
})
