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

test('a visitor lands on any page without logging in', async ({ page }) => {
  await page.goto('./spend');
  await expect(page).toHaveURL(/\/spend$/);
  await expect(page.getByRole('heading', { name: 'LLM spend' })).toBeVisible();
  await expect(page.getByTestId('spend-pill')).toContainText('₹');
  await expect(page.getByRole('progressbar', { name: 'Budget used this month' })).toBeVisible();
  await expect(page.getByRole('table', { name: 'Recent LLM calls' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Edit' })).toHaveCount(0); // owner only
  await expect(page.getByRole('button', { name: 'Log out' })).toHaveCount(0);
});

test('two visitors do not see each other’s questions', async ({ page, browser }) => {
  await page.goto('./');
  await page.getByTestId('question-input').fill('How many customers do we have?');
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('answer-summary')).toContainText('customers', { timeout: 20_000 });
  const other = await (await browser.newContext()).newPage();
  const history = other.waitForResponse((r) => r.url().includes('/api/questions?'));
  await other.goto('./history');
  expect(await (await history).json()).toMatchObject({ items: [] });
});

test('the owner can log in at /login, edit the budget and log out', async ({ page }) => {
  await page.goto('./login');
  await page.getByLabel('Username').fill(USER);
  await page.getByLabel('Password').fill('definitely-wrong');
  await page.getByRole('button', { name: 'Log in' }).click();
  await expect(page.getByTestId('login-error')).toBeVisible();

  await logIn(page);
  await expect(page.getByTestId('current-user')).toHaveText(USER);
  await page.getByRole('link', { name: 'Spend', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Edit' })).toBeVisible();
  await page.getByRole('button', { name: 'Log out' }).click();
  await expect(page.getByTestId('current-user')).toHaveCount(0);
});
