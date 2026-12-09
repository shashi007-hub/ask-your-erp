import { expect, test } from '@playwright/test';

// Runs against the stub LLM (make e2e): scripted SQL from config/stub_llm.yaml, executed for real
// against the Odoo demo database.
const USER = process.env['DEMO_USERNAME'] ?? 'demo';
const PASSWORD = process.env['DEMO_PASSWORD'] ?? '';

test.beforeEach(async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Username').fill(USER);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Log in' }).click();
  await expect(page).toHaveURL(/\/ask$/);
});

test('ask a question: answer, result, SQL and tables appear; spend refreshes', async ({ page }) => {
  await page.getByTestId('question-input').fill('How many customers do we have?');
  const spendRefresh = page.waitForResponse(
    (r) => r.url().includes('/api/usage/summary') && r.ok(),
  );
  await page.keyboard.press('Enter');

  await expect(page.getByTestId('answer-summary')).toContainText('customers', { timeout: 20_000 });
  await expect(page.getByRole('cell', { name: '5' })).toBeVisible();
  await expect(page.getByTestId('sql-panel')).toContainText('FROM res_partner');
  await expect(page.getByTestId('tables-used')).toContainText('res_partner');
  await expect(page.getByTestId('answer-meta')).toContainText('₹');
  await spendRefresh;
});

test('a question the ERP cannot answer is refused, not guessed', async ({ page }) => {
  await page.getByTestId('question-input').fill('What is the average salary?');
  await page.getByTestId('ask-button').click();

  const card = page.getByTestId('answer-card');
  await expect(card).toContainText('Cannot answer from this data', { timeout: 20_000 });
  await expect(card).toContainText('payroll');
  await expect(page.getByTestId('sql-panel')).toHaveCount(0);
});
