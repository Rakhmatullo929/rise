import assert from "node:assert/strict";
import { test } from "node:test";

import { formatPhone, normalizePhone } from "./phone.ts";

test("нормализует номер так же, как бэкенд", () => {
  assert.equal(normalizePhone("+998 90 123 45 67"), "+998901234567");
  assert.equal(normalizePhone("(90) 123-45-67"), "+998901234567");
  assert.equal(normalizePhone("901234567"), "+998901234567");
  assert.equal(normalizePhone("+7 912 345 67 89"), "+79123456789");
});

test("отклоняет неполные и лишние цифры", () => {
  assert.equal(normalizePhone("12345"), null);
  assert.equal(normalizePhone("+998 90 123 45"), null);
  assert.equal(normalizePhone("+998 90 123 45 678"), null);
});

test("форматирует номер Узбекистана для показа", () => {
  assert.equal(formatPhone("+998509008858"), "+998 50 900 88 58");
  assert.equal(formatPhone("+79123456789"), "+79123456789");
});
