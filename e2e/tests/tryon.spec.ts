import path from "node:path";

import { expect, test } from "@playwright/test";

const PHOTO = path.resolve(__dirname, "../../docs/design/demo-images/fitting-full-body.webp");

test("гость примеряет футболку на заглушке", async ({ page }) => {
  await page.goto("/ru/product/basic-tee");
  await page.getByRole("link", { name: "Примерить на себе" }).click();
  await expect(page.getByRole("heading", { name: "Примерочная" })).toBeVisible();

  // Без согласия фото не отправляется.
  await page.locator("#tryon-file").setInputFiles(PHOTO);
  await expect(page.getByText("Отметьте согласие, чтобы загрузить фото.")).toBeVisible();

  await page.getByRole("checkbox").check();
  await page.locator("#tryon-file").setInputFiles(PHOTO);
  await expect(page.getByText("Другое фото").first()).toBeVisible();

  await page.getByRole("button", { name: "Примерить", exact: true }).click();
  await expect(page.getByRole("slider", { name: "Сравнить: до и после" })).toBeVisible({ timeout: 30_000 });
  // Повтор той же пары «фото + вещь» приходит из кэша и не тратит примерку, поэтому число не фиксируем.
  await expect(page.getByText(/Осталось примерок: [23] из 3/)).toBeVisible();
});
