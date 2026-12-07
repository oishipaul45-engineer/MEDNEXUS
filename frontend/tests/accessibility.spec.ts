import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test('Authentication accessibility audit', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', {
    name: 'Welcome back.'
  })).toBeVisible();

  const results = await new AxeBuilder({ page })
    .withTags([
      'wcag2a',
      'wcag2aa',
      'wcag21a',
      'wcag21aa'
    ])
    .analyze();

  console.log(JSON.stringify(
    results.violations.map(v => ({
      id: v.id,
      impact: v.impact,
      description: v.description,
      elements: v.nodes.map(n => ({
        target: n.target,
        issue: n.failureSummary
      }))
    })), null, 2
  ));

  expect(results.violations).toEqual([]);
});

test('Authentication keyboard navigation', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', {
    name: 'Welcome back.'
  })).toBeVisible();

  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Email address')).toBeFocused();

  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Password', {
    exact: true
  })).toBeFocused();
});

test('Registration form interaction', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', {
    name: 'New to MEDNEXUS? Create account'
  }).click();

  await expect(page.getByLabel('Full name')).toBeVisible();
  await expect(page.getByLabel('Email address')).toBeVisible();
  await expect(page.getByRole('button', {
    name: /Create account/
  })).toBeVisible();
});

test('Mobile authentication layout', async ({ page }) => {
  await page.setViewportSize({
    width: 390,
    height: 844
  });

  await page.goto('/');
  await expect(page.getByLabel('Email address')).toBeVisible();

  const overflow = await page.evaluate(() =>
    document.documentElement.scrollWidth > window.innerWidth
  );

  expect(overflow).toBe(false);
});
