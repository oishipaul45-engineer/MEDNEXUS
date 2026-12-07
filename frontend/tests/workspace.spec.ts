import { existsSync } from "node:fs";
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.skip(
  !existsSync("playwright-session.json"),
  "Requires local authenticated session",
);

test.use({
  storageState: "playwright-session.json",
});

const sectors = [
  "NEXUS",
  "ORACLE",
  "CHRONOS",
  "FLUX",
  "ORIGIN",
  "PARADOX",
  "SENTINEL",
  "AXIOM",
];

test("Workspace accessibility", async ({ page }) => {
  test.setTimeout(240000);

  await page.goto("/");
  await expect(page.locator("#mn-main")).toBeVisible({
    timeout: 30000,
  });

  const reports = [];

  async function audit(name: string) {
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();

    reports.push({
      page: name,
      violations: result.violations.map((v) => ({
        id: v.id,
        impact: v.impact,
        elements: v.nodes.map((n) => n.target),
      })),
    });
  }

  await audit("Homepage");

  for (const sector of sectors) {
    await page.locator('[aria-controls="mn-navigation"]').click();

    await page
      .locator("#mn-navigation")
      .getByRole("button", {
        name: new RegExp(sector, "i"),
      })
      .click();

    await page.waitForTimeout(1200);
    await audit(sector);
  }

  console.log("=== ACCESSIBILITY REPORT ===");
  console.log(JSON.stringify(reports, null, 2));

  expect(reports).toHaveLength(9);
  expect(reports.filter((r) => r.violations.length > 0)).toEqual([]);
});

test("Workspace mobile layout", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.locator("#mn-main")).toBeVisible();

  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth > innerWidth,
    ),
  ).toBe(false);
});
