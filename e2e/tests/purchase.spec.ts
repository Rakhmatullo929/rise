import { expect, test } from "@playwright/test";

import { emptyCart, login } from "./helpers";

test("поиск → карточка → корзина → заказ → тестовая оплата", async ({ page }) => {
  await login(page);
  await emptyCart(page);

  await page.goto("/ru");
  const search = page.getByRole("combobox", { name: "Найти вещь или артикул" });
  await search.fill("футболка");
  await search.press("Enter");
  await expect(page).toHaveURL(/\/ru\/search\?q=/);
  await page.getByRole("link", { name: /Футболка базовая/ }).first().click();

  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Футболка базовая");
  // Первый размер в наличии: тестовые покупки со временем раскупают отдельные размеры.
  await page
    .getByRole("group", { name: /Размер/ })
    .locator("button:not([disabled])")
    .filter({ hasText: /^(X{0,3}[SML]|\d{2})$/ })
    .first()
    .click();
  await page.getByRole("button", { name: "В корзину" }).click();
  await expect(page.getByText("Добавлено в корзину")).toBeVisible();

  await page.goto("/ru/cart");
  await page.getByRole("link", { name: "Оформить заказ" }).click();
  await expect(page.getByRole("heading", { name: "Оформление заказа" })).toBeVisible();
  await page.getByLabel("Имя").fill("Тест");
  await page.getByText("Самовывоз из магазина").click();
  await page.getByText("Картой онлайн", { exact: true }).click();
  await page.getByRole("button", { name: "Перейти к оплате" }).click();

  // Тестовая страница оплаты вместо Atmos.
  await expect(page.getByText("Тестовая оплата")).toBeVisible();
  await page.getByRole("button", { name: "Оплатить" }).click();

  await expect(page).toHaveURL(/\/ru\/orders\/R\d+\?from=payment/);
  await expect(page.getByText("Оплата прошла. Спасибо!")).toBeVisible();
});
