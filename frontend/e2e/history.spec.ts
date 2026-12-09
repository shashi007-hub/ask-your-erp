import { expect, test } from '@playwright/test';

const USER = process.env['DEMO_USERNAME'] ?? 'demo';
const PASSWORD = process.env['DEMO_PASSWORD'] ?? '';

test('history: a past question opens with its answer and can be run again', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Username').fill(USER);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Log in' }).click();
  await page.getByTestId('question-input').fill('How many customers do we have?');
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('answer-summary')).toContainText('customers', { timeout: 20_000 });

  await page.getByRole('link', { name: 'History' }).click();
  await page.getByTestId('history-search').fill('customers do we have');
  await page.getByTestId('history-list').getByRole('button').first().click();
  const detail = page.getByTestId('question-detail');
  await expect(detail).toContainText('customers');
  await expect(page.getByTestId('sql-panel')).toContainText('FROM res_partner');

  await page.getByTestId('rerun').click();
  await expect(page).toHaveURL(/\/ask\?id=/);
  await expect(page.getByTestId('answer-summary')).toContainText('customers', { timeout: 20_000 });
});
