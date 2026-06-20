/**
 * E2E: Authentication flows — register, login, forgot-password, and guard
 * redirect for unauthenticated users.
 *
 * These tests run without a pre-saved storage state because they exercise
 * the unauthenticated entry points.
 */

import { test, expect } from './fixtures'

// Unique timestamp suffix so repeated local runs don't clash on email uniqueness.
const ts = () => Date.now()

test.describe('Authentication', () => {
  // ── Registration ─────────────────────────────────────────────────────────

  test('user can navigate to register page from login', async ({ page }) => {
    await page.goto('/login')
    // There should be a link or button to create an account.
    const createLink = page.locator('a,button').filter({ hasText: /create|register|sign up/i }).first()
    await expect(createLink).toBeVisible()
    await createLink.click()
    await expect(page).toHaveURL(/register|signup/)
  })

  test('registration form accepts valid data and redirects', async ({ page }) => {
    await page.goto('/register')
    const email = `e2e_reg_${ts()}@example.com`

    await page.fill('[name=full_name]', 'E2E Test User')
    await page.fill('[name=email]', email)
    await page.fill('[name=password]', 'TestPassword123!')
    await page.click('button[type=submit]')

    // After successful registration the user is typically redirected to
    // the login page with a success indicator, or to the dashboard.
    await page.waitForURL(/login|dashboard|verify/, { timeout: 10_000 }).catch(() => {})
    const url = page.url()
    expect(
      url.includes('login') || url.includes('dashboard') || url.includes('verify')
    ).toBeTruthy()
  })

  test('registration shows error for invalid email', async ({ page }) => {
    await page.goto('/register')
    await page.fill('[name=full_name]', 'Bad Email')
    await page.fill('[name=email]', 'not-an-email')
    await page.fill('[name=password]', 'TestPassword123!')
    await page.click('button[type=submit]')

    // Should show an error — either inline field error or toast.
    const errorLocator = page.locator(
      '[class*=error],[class*=danger],[role=alert],[aria-invalid]'
    ).first()
    await expect(errorLocator).toBeVisible({ timeout: 5_000 })
  })

  test('registration shows error for weak password', async ({ page }) => {
    await page.goto('/register')
    await page.fill('[name=full_name]', 'Weak Pwd')
    await page.fill('[name=email]', `weakpwd_${ts()}@example.com`)
    await page.fill('[name=password]', 'short')
    await page.click('button[type=submit]')

    const errorLocator = page.locator(
      '[class*=error],[class*=danger],[role=alert],[aria-invalid]'
    ).first()
    await expect(errorLocator).toBeVisible({ timeout: 5_000 })
  })

  // ── Login ─────────────────────────────────────────────────────────────────

  test('login page renders email and password fields', async ({ page }) => {
    await page.goto('/login')
    await expect(page.locator('[name=email]')).toBeVisible()
    await expect(page.locator('[name=password]')).toBeVisible()
    await expect(page.locator('button[type=submit]')).toBeVisible()
  })

  test('login with valid credentials redirects to dashboard', async ({ page, authPage }) => {
    await authPage.goto()
    await authPage.login(
      process.env.TEST_USER_EMAIL ?? 'testuser@example.com',
      process.env.TEST_USER_PASSWORD ?? 'testpassword123'
    )
    await expect(page).toHaveURL(/dashboard/, { timeout: 10_000 })
  })

  test('login with wrong password shows error and stays on login', async ({ page }) => {
    await page.goto('/login')
    await page.fill('[name=email]', 'testuser@example.com')
    await page.fill('[name=password]', 'definitely-wrong-password-xyz')
    await page.click('button[type=submit]')

    // Must stay on login page.
    await expect(page).not.toHaveURL(/dashboard/, { timeout: 5_000 }).catch(() => {})
    await expect(page).toHaveURL(/login/)

    // Should show an error message.
    const errorLocator = page
      .locator('[class*=error],[class*=danger],[role=alert]')
      .first()
    await expect(errorLocator).toBeVisible({ timeout: 5_000 })
  })

  test('login with unknown email shows error', async ({ page }) => {
    await page.goto('/login')
    await page.fill('[name=email]', `nobody_${ts()}@example.com`)
    await page.fill('[name=password]', 'AnyPassword123!')
    await page.click('button[type=submit]')

    await expect(page).toHaveURL(/login/)
    const errorLocator = page
      .locator('[class*=error],[class*=danger],[role=alert]')
      .first()
    await expect(errorLocator).toBeVisible({ timeout: 5_000 })
  })

  // ── Forgot Password ───────────────────────────────────────────────────────

  test('forgot password link is visible on login page', async ({ page }) => {
    await page.goto('/login')
    const forgotLink = page.locator('a,button').filter({ hasText: /forgot|reset/i }).first()
    await expect(forgotLink).toBeVisible()
  })

  test('forgot password page shows 2-step flow', async ({ page }) => {
    await page.goto('/forgot-password')
    await expect(page.getByText(/reset|forgot/i).first()).toBeVisible()

    // Step 1: email field present.
    await expect(page.locator('[name=email]')).toBeVisible()
    await page.fill('[name=email]', 'testuser@example.com')
    await page.click('button[type=submit]')

    // After submitting the email, the form should show a second step
    // (OTP input) or a success message.
    await page.waitForTimeout(1_000)
    const hasOtpField = await page.locator('[name=otp],[name=code],[placeholder*=OTP]').isVisible()
    const hasSuccessMsg = await page
      .locator('[class*=success],[role=alert]')
      .filter({ hasText: /sent|check|email/i })
      .isVisible()
    expect(hasOtpField || hasSuccessMsg).toBeTruthy()
  })

  // ── Auth Guard ────────────────────────────────────────────────────────────

  test('unauthenticated user is redirected to login when visiting dashboard', async ({ page }) => {
    // Navigate without any saved storage state.
    await page.goto('/dashboard')
    await expect(page).toHaveURL(/login/, { timeout: 8_000 })
  })

  test('unauthenticated user is redirected to login when visiting settings', async ({ page }) => {
    await page.goto('/settings')
    await expect(page).toHaveURL(/login/, { timeout: 8_000 })
  })

  test('unauthenticated user is redirected to login when visiting history', async ({ page }) => {
    await page.goto('/history')
    await expect(page).toHaveURL(/login/, { timeout: 8_000 })
  })

  test('unauthenticated user is redirected to login when visiting performance', async ({ page }) => {
    await page.goto('/performance')
    await expect(page).toHaveURL(/login/, { timeout: 8_000 })
  })
})
