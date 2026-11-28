import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const PAGES = ["/ru", "/ru/catalog", "/ru/product/basic-tee", "/ru/cart", "/ru/tryon?product=basic-tee", "/uz/catalog"];

for (const url of PAGES) {
  test(`доступность: ${url}`, async ({ page }) => {
    await page.goto(url);
    await page.waitForLoadState("networkidle");
    const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
    const serious = result.violations.filter((v) => v.impact === "critical" || v.impact === "serious");
    const report = serious.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(", ")}`);
    expect(report, report.join("\n")).toEqual([]);
  });
}
