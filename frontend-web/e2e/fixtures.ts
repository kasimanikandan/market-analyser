/**
 * Shared Playwright fixtures and Page Object Models.
 *
 * Import `{ test, expect }` from this file instead of `@playwright/test`
 * in every spec file to get the page objects automatically injected.
 */

import { test as base, expect, Page, Locator } from '@playwright/test'

// ── Page Object Models ────────────────────────────────────────────────────────

export class AuthPage {
  readonly page: Page

  constructor(page: Page) {
    this.page = page
  }

  async goto(): Promise<void> {
    await this.page.goto('/login')
  }

  async login(email: string, password: string): Promise<void> {
    await this.page.fill('[name=email]', email)
    await this.page.fill('[name=password]', password)
    await this.page.click('button[type=submit]')
  }

  async register(name: string, email: string, password: string): Promise<void> {
    await this.page.goto('/register')
    await this.page.fill('[name=full_name]', name)
    await this.page.fill('[name=email]', email)
    await this.page.fill('[name=password]', password)
    await this.page.click('button[type=submit]')
  }

  async forgotPassword(email: string): Promise<void> {
    await this.page.goto('/forgot-password')
    await this.page.fill('[name=email]', email)
    await this.page.click('button[type=submit]')
  }

  /** Returns the visible error element (any element with a danger/error class or role=alert). */
  errorMessage(): Locator {
    return this.page
      .locator('[class*=danger],[class*=error],[role=alert]')
      .first()
  }
}

export class DashboardPage {
  readonly page: Page

  constructor(page: Page) {
    this.page = page
  }

  async goto(): Promise<void> {
    await this.page.goto('/dashboard')
  }

  async triggerAnalysis(exchange: string = 'NSE'): Promise<void> {
    // Select the exchange if a dropdown/selector is visible.
    const selector = this.page.locator('[data-testid=exchange-select]')
    if (await selector.isVisible()) {
      await selector.selectOption(exchange)
    }
    await this.page.getByRole('button', { name: /run analysis/i }).click()
  }

  async expectRecommendationCards(): Promise<void> {
    await expect(
      this.page.locator('[data-testid=recommendation-card], [class*=RecommendationCard]').first()
    ).toBeVisible({ timeout: 30_000 })
  }

  runAnalysisButton(): Locator {
    return this.page.getByRole('button', { name: /run analysis/i })
  }

  navLink(label: string): Locator {
    return this.page.getByRole('link', { name: label })
  }
}

export class SettingsPage {
  readonly page: Page

  constructor(page: Page) {
    this.page = page
  }

  async goto(): Promise<void> {
    await this.page.goto('/settings')
  }

  async selectProvider(provider: 'anthropic' | 'openai' | 'gemini' | 'groq'): Promise<void> {
    const labelMap: Record<string, string> = {
      anthropic: 'Anthropic',
      openai: 'OpenAI',
      gemini: 'Google Gemini',
      groq: 'Groq',
    }
    const label = labelMap[provider]
    await this.page.locator(`button:has-text("${label}"), [data-testid="provider-${provider}"]`).click()
  }

  async save(): Promise<void> {
    await this.page.getByRole('button', { name: /save/i }).click()
  }

  successToast(): Locator {
    return this.page.locator('[class*=toast],[role=status],[class*=success]').filter({
      hasText: /saved|success/i,
    })
  }
}

export class HistoryPage {
  readonly page: Page

  constructor(page: Page) {
    this.page = page
  }

  async goto(): Promise<void> {
    await this.page.goto('/history')
  }
}

export class PerformancePage {
  readonly page: Page

  constructor(page: Page) {
    this.page = page
  }

  async goto(): Promise<void> {
    await this.page.goto('/performance')
  }

  horizonTab(label: string): Locator {
    return this.page.locator(`button:has-text("${label}"), [role=tab]:has-text("${label}")`)
  }
}

export class AdminPage {
  readonly page: Page

  constructor(page: Page) {
    this.page = page
  }

  async gotoSystemHealth(): Promise<void> {
    await this.page.goto('/admin/system')
  }

  async gotoUsers(): Promise<void> {
    await this.page.goto('/admin/users')
  }
}

// ── Extended test fixture ─────────────────────────────────────────────────────

type Fixtures = {
  authPage: AuthPage
  dashboardPage: DashboardPage
  settingsPage: SettingsPage
  historyPage: HistoryPage
  performancePage: PerformancePage
  adminPage: AdminPage
}

export const test = base.extend<Fixtures>({
  authPage: async ({ page }, use) => {
    await use(new AuthPage(page))
  },
  dashboardPage: async ({ page }, use) => {
    await use(new DashboardPage(page))
  },
  settingsPage: async ({ page }, use) => {
    await use(new SettingsPage(page))
  },
  historyPage: async ({ page }, use) => {
    await use(new HistoryPage(page))
  },
  performancePage: async ({ page }, use) => {
    await use(new PerformancePage(page))
  },
  adminPage: async ({ page }, use) => {
    await use(new AdminPage(page))
  },
})

export { expect }
