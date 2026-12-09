import { expect, test } from '@playwright/test';

const USER = process.env['DEMO_USERNAME'] ?? 'demo';
const PASSWORD = process.env['DEMO_PASSWORD'] ?? '';

test('schema explorer: search a business word, open a table card', async ({ page }) => {
  await page.goto('/login?next=%2Fschema');
  await page.getByLabel('Username').fill(USER);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Log in' }).click();
  await expect(page).toHaveURL(/\/schema$/);
  await expect(page.getByTestId('index-status')).toContainText('cards');

  await page.getByTestId('schema-search').fill('sales order');
  const card = page.getByRole('button', { name: /^sale_order\b/ });
  await card.click();

  const drawer = page.getByRole('dialog', { name: 'sale_order' });
  await expect(drawer).toContainText('partner_id');
  await expect(drawer).toContainText('res_partner');
  await page.keyboard.press('Escape');
  await expect(drawer).toHaveCount(0);
});
