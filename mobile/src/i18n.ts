import type { Locale } from '@rise/shared';
import en from '@rise/shared/dictionaries/en.json';
import ru from '@rise/shared/dictionaries/ru.json';
import uz from '@rise/shared/dictionaries/uz.json';

/** Те же тексты, что на сайте: словари лежат в @rise/shared. */
export type Dictionary = typeof ru;

export const dictionaries: Record<Locale, Dictionary> = { ru, uz, en };
