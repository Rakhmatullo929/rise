/**
 * Собирает dist/theme.css (тема Tailwind CSS v4 для сайта) из src/index.ts.
 *   node scripts/build-css.ts          — записать файл
 *   node scripts/build-css.ts --check  — проверить, что файл актуален (для CI)
 */
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { colors, radius } from "../src/index.ts";

const kebab = (name: string) => name.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);

const lines = [
  "/* Сгенерировано packages/tokens/scripts/build-css.ts из src/index.ts — не редактировать вручную. */",
  "@theme {",
  "  --color-*: initial;",
  ...Object.entries(colors).map(([name, value]) => `  --color-${kebab(name)}: ${value};`),
  "  --font-sans: var(--font-onest), \"Helvetica Neue\", Arial, sans-serif;",
  ...Object.entries(radius).map(([name, value]) => `  --radius-${name}: ${value}px;`),
  "}",
  "",
];
const css = lines.join("\n");
const target = fileURLToPath(new URL("../dist/theme.css", import.meta.url));

if (process.argv.includes("--check")) {
  let current = "";
  try {
    current = readFileSync(target, "utf8");
  } catch {
    // файла ещё нет
  }
  if (current !== css) {
    console.error("dist/theme.css устарел: выполните `npm run tokens`.");
    process.exit(1);
  }
  console.log("dist/theme.css актуален.");
} else {
  writeFileSync(target, css);
  console.log(`Записан ${target}`);
}
