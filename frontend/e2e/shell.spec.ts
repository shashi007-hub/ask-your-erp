import { Page, expect, test } from '@playwright/test';

const USER = process.env['DEMO_USERNAME'] ?? 'demo';
const PASSWORD = process.env['DEMO_PASSWORD'] ?? '';

async function logIn(page: Page): Promise<void> {
  await page.getByLabel('Username').fill(USER);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Log in' }).click();
}

test.beforeAll(() => {
  expect(PASSWORD, 'set DEMO_PASSWORD (make e2e reads it from .env)').not.toBe('');
});

test('a visitor is sent to login, then lands where they were going', async ({ page }) => {
  await page.goto('/spend');
  await expect(page).toHaveURL(/\/login\?next=%2Fspend$/);
  await logIn(page);

  await expect(page).toHaveURL(/\/spend$/);
  await expect(page.getByRole('heading', { name: 'LLM spend' })).toBeVisible();
  await expect(page.getByTestId('current-user')).toHaveText(USER);
  await expect(page.getByTestId('spend-pill')).toContainText('₹');
  await expect(page.getByRole('progressbar', { name: 'Budget used this month' })).toBeVisible();
  await expect(page.getByRole('table', { name: 'Recent LLM calls' })).toBeVisible();
});

test('wrong password shows an error and stays on login', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Username').fill(USER);
  await page.getByLabel('Password').fill('definitely-wrong');
  await page.getByRole('button', { name: 'Log in' }).click();
  await expect(page.getByTestId('login-error')).toBeVisible();
  await expect(page).toHaveURL(/\/login/);
});

test('logout ends the session', async ({ page }) => {
  await page.goto('/');
  await logIn(page);
  await expect(page).toHaveURL(/\/ask$/);
  await page.getByRole('button', { name: 'Log out' }).click();
  await expect(page).toHaveURL(/\/login/);

  await page.goto('/spend');
  await expect(page).toHaveURL(/\/login\?next=/);
});
