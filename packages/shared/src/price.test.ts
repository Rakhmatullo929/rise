import assert from "node:assert/strict";
import { test } from "node:test";

import { formatPrice } from "./price.ts";

const NBSP = " ";

test("форматирует цену в сумах по языку", () => {
  assert.equal(formatPrice(1250000), `1${NBSP}250${NBSP}000${NBSP}сум`);
  assert.equal(formatPrice(890000, "uz"), `890${NBSP}000${NBSP}so‘m`);
  assert.equal(formatPrice(1250000, "en"), `1,250,000${NBSP}UZS`);
});

test("не группирует короткие суммы и показывает минус", () => {
  assert.equal(formatPrice(500), `500${NBSP}сум`);
  assert.equal(formatPrice(-20000), `−20${NBSP}000${NBSP}сум`);
});

test("отклоняет нечисловые значения", () => {
  assert.throws(() => formatPrice(Number.NaN), RangeError);
});
