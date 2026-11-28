import { expect, type Page } from "@playwright/test";

export const BUYER = {
  phone: process.env.E2E_PHONE ?? "900000099",
  password: process.env.E2E_PASSWORD ?? "Rise-e2e-2026",
};

/** Вход по телефону и паролю через окно входа сайта. */
export async function login(page: Page) {
  await page.goto("/ru/account");
  await page.getByRole("main").getByRole("button", { name: "Вход" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Телефон").fill(BUYER.phone);
  await dialog.getByLabel("Пароль").fill(BUYER.password);
  await dialog.getByRole("button", { name: "Войти", exact: true }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
}

/** Очищает корзину покупателя через API, чтобы тесты не зависели друг от друга. */
export async function emptyCart(page: Page) {
  const headers = { "X-Rise-Client": "web" };
  const cart = await (await page.request.get("/api/v1/cart", { headers })).json();
  for (const item of cart.items ?? []) {
    await page.request.delete(`/api/v1/cart/items/${item.id}`, { headers });
  }
}
