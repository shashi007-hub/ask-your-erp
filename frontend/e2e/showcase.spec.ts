import { expect, test } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  await page.goto('./');
  await expect(page).toHaveURL(/\/ask$/);
});

test('home page shows persona and edge-case questions; clicking one runs it', async ({ page }) => {
  await expect(page.getByTestId('showcase-sales-manager')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Edge cases', exact: true })).toBeVisible();
  await page.screenshot({ path: 'test-results/showcase-home.png', fullPage: true });

  await page.getByRole('button', { name: 'Delete all cancelled sales orders.' }).click();
  await expect(page.getByText('“Delete all cancelled sales orders.”')).toBeVisible();
  await expect(page.getByTestId('showcase-guardrails')).toHaveCount(0); // hidden once a run starts
});
