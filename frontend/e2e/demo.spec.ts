import { expect, test } from '@playwright/test';

// Demo recording (make demo-video): five real questions against the REAL model, ~₹0.25.
// Skipped in `make e2e`, which runs on the stub LLM.
const USER = process.env['DEMO_USERNAME'] ?? 'demo';
const PASSWORD = process.env['DEMO_PASSWORD'] ?? '';
const QUESTIONS = [
  'What are the top 5 products by revenue in confirmed sales orders?',
  'Which customers have overdue invoices, and how much is overdue per customer?',
  'How much stock do we hold in each warehouse?',
  'Which vendors have confirmed purchase orders that are not fully received yet?',
  'What is the average salary of our employees?',
];

test.skip(!process.env['DEMO_VIDEO'], 'set DEMO_VIDEO=1 (make demo-video)');
test.use({ video: 'on', viewport: { width: 1440, height: 900 } });
test.setTimeout(300_000);

test('demo: five questions, answers with SQL and tables', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Username').fill(USER);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Log in' }).click();
  await expect(page).toHaveURL(/\/ask$/);

  for (const question of QUESTIONS) {
    await page.getByTestId('question-input').fill(question);
    await page.keyboard.press('Enter');
    await expect(page.getByTestId('answer-card')).toBeVisible({ timeout: 90_000 });
    await page.waitForTimeout(3_000); // let the viewer read the answer
    await page.mouse.wheel(0, 600);
    await page.waitForTimeout(2_500);
    await page.mouse.wheel(0, -2_000);
  }
  await page.getByRole('link', { name: 'Spend', exact: true }).click();
  await page.waitForTimeout(4_000);
});
