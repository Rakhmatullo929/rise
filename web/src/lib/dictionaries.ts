import { notFound } from "next/navigation";
import { lang } from "next/root-params";

import { isLocale, type Locale } from "@rise/shared";

import type ru from "@/dictionaries/ru.json";

export type Dictionary = typeof ru;

const dictionaries: Record<Locale, () => Promise<Dictionary>> = {
  ru: () => import("@/dictionaries/ru.json").then((module) => module.default),
  uz: () => import("@/dictionaries/uz.json").then((module) => module.default),
  en: () => import("@/dictionaries/en.json").then((module) => module.default),
};

/** Текущий язык из адреса: /ru, /uz или /en. */
export async function getLocale(): Promise<Locale> {
  const value = await lang();
  if (!isLocale(value)) {
    notFound();
  }
  return value;
}

export async function getDictionary(): Promise<Dictionary> {
  return dictionaries[await getLocale()]();
}
