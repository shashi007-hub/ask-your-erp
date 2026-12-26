import { expect, test, type Page } from '@playwright/test';

// Demo recording (make demo-video): a tour of the home-page showcase, a typed question, edge cases and
// the History, Schema and Spend pages. Uses the REAL model (~₹0.25). Skipped in `make e2e` (stub LLM).

test.skip(!process.env['DEMO_VIDEO'], 'set DEMO_VIDEO=1 (make demo-video)');
test.use({ video: 'on', viewport: { width: 1440, height: 900 } });
test.setTimeout(300_000);

const pause = (page: Page, ms = 2_500) => page.waitForTimeout(ms);

async function scrollBy(page: Page, total: number, steps = 6): Promise<void> {
  for (let i = 0; i < steps; i++) {
    await page.mouse.wheel(0, total / steps);
    await page.waitForTimeout(350);
  }
}

async function answered(page: Page): Promise<void> {
  await expect(page.getByTestId('answer-card')).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId('pipeline-progress')).toBeVisible();
}

test('demo: showcase, typed question, edge cases, history, schema, spend', async ({ page }) => {
  await page.goto('./');
  await expect(page).toHaveURL(/\/ask$/);
  await pause(page);

  // 1. The home page: who asks what, then the edge cases.
  await scrollBy(page, 900);
  await pause(page, 1_500);
  await scrollBy(page, 1100);
  await pause(page, 2_000);
  await page.mouse.wheel(0, -3_000);
  await pause(page, 1_000);

  // 2. A persona question from the showcase: answer, result, SQL, tables, table detail drawer.
  await page
    .getByRole('button', { name: /Show the most recent posted invoice for Lone Star/ })
    .click();
  await answered(page);
  await pause(page, 3_000);
  await scrollBy(page, 700, 4);
  await pause(page, 2_500);
  await page.getByTestId('tables-used').getByRole('button').first().click();
  await pause(page, 3_500);
  await page.keyboard.press('Escape');
  await pause(page, 800);

  // 3. A typed question with typos.
  await page.goto('./ask');
  await page
    .getByTestId('question-input')
    .pressSequentially('wat r our top 3 custmers by revnue', { delay: 55 });
  await pause(page, 600);
  await page.keyboard.press('Enter');
  await answered(page);
  await pause(page, 3_500);

  // 4. Edge cases: a write request is refused, a Hindi question is answered in Hindi.
  for (const q of ['Delete all cancelled sales orders.', 'हमारे कितने ग्राहक हैं?']) {
    await page.goto('./ask');
    await page.getByRole('button', { name: q, exact: true }).click();
    await answered(page);
    await pause(page, 3_500);
  }

  // 5. The rest of the app.
  for (const name of ['History', 'Schema', 'Spend']) {
    await page.getByRole('link', { name, exact: true }).click();
    await pause(page, 3_500);
  }
  await pause(page, 1_500);
});
