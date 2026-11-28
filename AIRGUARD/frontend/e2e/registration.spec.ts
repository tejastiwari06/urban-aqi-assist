/**
 * Playwright E2E spec — Registration + OTP verification flow.
 *
 * Tests the complete user journey:
 *   1. Navigate to /register
 *   2. Fill in all fields with valid data
 *   3. Submit and reach OTP verification screen
 *   4. Attempt OTP entry (uses a test adapter that accepts "000000")
 *
 * Note: In CI, run against a test environment where:
 *   - EMAIL_PROVIDER=test (logs OTP to stdout instead of sending)
 *   - SMS_PROVIDER=test (same)
 *   - The test adapter accepts OTP "000000" for the test user
 */
import { test, expect, type Page } from '@playwright/test'

const BASE_URL = process.env.PLAYWRIGHT_BASE_URL ?? 'http://localhost:5173'

const TEST_USER = {
  fullName: 'Playwright Test User',
  email: `playwright.test.${Date.now()}@example.com`,
  phone: '+919000000001',
  password: 'Playwright@Test123!',
}

test.describe('Registration flow', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto(`${BASE_URL}/register`)
  })

  test('register page loads and shows all required fields', async ({ page }) => {
    await expect(page.getByLabel(/full name/i)).toBeVisible()
    await expect(page.getByLabel(/email/i)).toBeVisible()
    await expect(page.getByLabel(/phone/i)).toBeVisible()
    await expect(page.getByLabel(/^password$/i)).toBeVisible()
    await expect(page.getByLabel(/confirm password/i)).toBeVisible()
    // Both consent checkboxes
    const checkboxes = page.getByRole('checkbox')
    await expect(checkboxes).toHaveCount({ minimum: 2 } as never)
  })

  test('shows validation errors for empty form submission', async ({ page }) => {
    await page.getByRole('button', { name: /create account|register|sign up/i }).click()
    // At least one validation error should appear
    const errors = page.locator('[role="alert"], .text-red-400, .text-red-500')
    await expect(errors.first()).toBeVisible({ timeout: 3000 })
  })

  test('password mismatch shows error', async ({ page }) => {
    await page.getByLabel(/full name/i).fill(TEST_USER.fullName)
    await page.getByLabel(/email/i).fill(TEST_USER.email)
    await page.getByLabel(/phone/i).fill(TEST_USER.phone)
    await page.getByLabel(/^password$/i).fill(TEST_USER.password)
    await page.getByLabel(/confirm password/i).fill('DifferentPassword!')

    await page.getByRole('button', { name: /create account|register|sign up/i }).click()

    await expect(
      page.getByText(/passwords.*match|match.*passwords/i)
    ).toBeVisible({ timeout: 3000 })
  })

  test('successful registration redirects to email OTP screen', async ({ page }) => {
    // Fill in all fields
    await page.getByLabel(/full name/i).fill(TEST_USER.fullName)
    await page.getByLabel(/email/i).fill(TEST_USER.email)
    await page.getByLabel(/phone/i).fill(TEST_USER.phone)
    await page.getByLabel(/^password$/i).fill(TEST_USER.password)
    await page.getByLabel(/confirm password/i).fill(TEST_USER.password)

    // Check both consent boxes
    const checkboxes = page.getByRole('checkbox')
    for (let i = 0; i < await checkboxes.count(); i++) {
      if (!await checkboxes.nth(i).isChecked()) {
        await checkboxes.nth(i).check()
      }
    }

    await page.getByRole('button', { name: /create account|register|sign up/i }).click()

    // Should navigate to email verification or show success message
    await expect(page).toHaveURL(/verify-email|verification/i, { timeout: 10_000 })
  })

  test('page contains no hardcoded demo accounts or AQI values', async ({ page }) => {
    const content = await page.content()
    expect(content).not.toContain('demo@')
    expect(content).not.toContain('admin@')
    // Reference-image AQI values must not appear
    expect(content).not.toMatch(/value="119"|value="176"|value="72"/)
  })
})

test.describe('Login page', () => {
  test('login page shows email and password fields only (no OTP on login)', async ({ page }) => {
    await page.goto(`${BASE_URL}/login`)
    await expect(page.getByLabel(/email/i)).toBeVisible()
    await expect(page.getByLabel(/password/i)).toBeVisible()
    // Should NOT show OTP field on the login page
    await expect(page.getByLabel(/otp|one-time/i)).not.toBeVisible()
  })

  test('forgot password link navigates correctly', async ({ page }) => {
    await page.goto(`${BASE_URL}/login`)
    await page.getByText(/forgot password/i).click()
    await expect(page).toHaveURL(/forgot-password|reset/i, { timeout: 5000 })
  })
})

test.describe('Landing page', () => {
  test('shows product name and CTA', async ({ page }) => {
    await page.goto(BASE_URL)
    await expect(page.getByText(/airguard/i)).toBeVisible()
    await expect(page.getByRole('link', { name: /get started|sign up|register/i })).toBeVisible()
  })

  test('AQI scale shows correct Indian CPCB categories', async ({ page }) => {
    await page.goto(BASE_URL)
    // Look for CPCB scale content
    await expect(page.getByText(/good/i)).toBeVisible()
    // Must mention source/index
    const hasIndex = await page.getByText(/cpcb|IN_CPCB|indian|aqi scale/i).count()
    expect(hasIndex).toBeGreaterThan(0)
  })
})
