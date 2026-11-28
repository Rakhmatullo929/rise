/** Телефоны в формате E.164. Правила совпадают с backend/apps/users/phone.py. */

const UZ_COUNTRY_CODE = "998";
const UZ_LOCAL_LENGTH = 9;

/** «90 123 45 67» → «+998901234567». Возвращает null, если номер неполный. */
export function normalizePhone(raw: string): string | null {
  let digits = raw.replace(/\D/g, "");
  if (digits.length === UZ_LOCAL_LENGTH) {
    digits = UZ_COUNTRY_CODE + digits;
  }
  if (digits.length < 10 || digits.length > 15) {
    return null;
  }
  if (digits.startsWith(UZ_COUNTRY_CODE) && digits.length !== UZ_COUNTRY_CODE.length + UZ_LOCAL_LENGTH) {
    return null;
  }
  return `+${digits}`;
}

/** «+998509008858» → «+998 50 900 88 58». Номера других стран возвращает как есть. */
export function formatPhone(e164: string): string {
  const match = /^\+998(\d{2})(\d{3})(\d{2})(\d{2})$/.exec(e164);
  if (!match) {
    return e164;
  }
  const [, operator, a, b, c] = match;
  return `+998 ${operator} ${a} ${b} ${c}`;
}
