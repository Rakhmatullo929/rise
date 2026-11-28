"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import type { Schemas } from "@rise/api-client";
import { formatPrice } from "@rise/shared";

import { useSession } from "@/components/session/session-provider";
import { track } from "@/lib/analytics";
import { apiErrorMessage } from "@/lib/browser-api";

type Quote = Schemas["Quote"];
type Address = Schemas["Address"];
type Payment = "online" | "cash";

const ADDRESS_FIELDS = [
  "city",
  "street",
  "house",
  "apartment",
  "landmark",
] as const;
type AddressFields = Record<(typeof ADDRESS_FIELDS)[number], string>;
const EMPTY_ADDRESS: AddressFields = {
  city: "",
  street: "",
  house: "",
  apartment: "",
  landmark: "",
};

const field =
  "h-12 w-full rounded-sm border border-line-strong bg-white px-3 text-base outline-none focus:border-ink";
const section = "flex flex-col gap-4 border-t border-line pt-6";
const sectionTitle = "text-lg font-semibold";

function newKey() {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `${Date.now().toString(16)}-0000-4000-8000-${Math.random().toString(16).slice(2, 14).padEnd(12, "0")}`;
}

export function CheckoutView() {
  const { api, dict, locale, ready, user, openAuth, reloadCart } = useSession();
  const t = dict.checkout;
  const router = useRouter();

  const [quote, setQuote] = useState<Quote | null>(null);
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [addressId, setAddressId] = useState<number | "new">("new");
  const [address, setAddress] = useState<AddressFields>(EMPTY_ADDRESS);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [comment, setComment] = useState("");
  const [method, setMethod] = useState("");
  const [zone, setZone] = useState<number | null>(null);
  const [payment, setPayment] = useState<Payment>("online");
  const [promoInput, setPromoInput] = useState("");
  const [promo, setPromo] = useState("");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // Один ключ на попытку: повторный клик или обрыв связи не создадут второй заказ.
  const idempotencyKey = useRef("");

  const loadQuote = useCallback(
    async (
      next: { method?: string; zone?: number | null; promo?: string } = {},
    ) => {
      const body = {
        delivery_method: next.method ?? method,
        delivery_zone: next.zone === undefined ? zone : next.zone,
        promo_code: next.promo ?? promo,
      };
      const { data, error: apiError } = await api.POST(
        "/api/v1/checkout/quote",
        { body },
      );
      if (data) {
        setQuote(data);
      } else {
        setError(apiErrorMessage(apiError, dict.errors));
      }
      return data;
    },
    [api, dict.errors, method, promo, zone],
  );

  useEffect(() => {
    if (!user) {
      return;
    }
    // Начальные данные формы приходят с сервера: расчёт, сохранённые адреса, данные профиля.
    /* eslint-disable react-hooks/set-state-in-effect */
    setName([user.first_name, user.last_name].filter(Boolean).join(" "));
    setPhone(user.phone ?? "");
    /* eslint-enable react-hooks/set-state-in-effect */
    void loadQuote().then((data) => data && track("begin_checkout", { value: data.total }));
    void api.GET("/api/v1/me/addresses").then(({ data }) => {
      const list = data ?? [];
      setAddresses(list);
      const preferred = list.find((item) => item.is_default) ?? list[0];
      if (preferred) {
        setAddressId(preferred.id);
        setAddress({ ...EMPTY_ADDRESS, ...pickAddress(preferred) });
        if (preferred.comment) {
          setComment(preferred.comment);
        }
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  if (!ready) {
    return <p className="text-graphite">{dict.orders.loading}</p>;
  }
  if (!user) {
    return (
      <div className="flex flex-col items-start gap-5">
        <p className="text-lg">{t.loginRequired}</p>
        <button
          type="button"
          onClick={() => openAuth("login")}
          className="h-13 rounded-sm bg-ink px-7 font-semibold text-white"
        >
          {t.login}
        </button>
      </div>
    );
  }
  if (!quote) {
    return <p className="text-graphite">{error || dict.orders.loading}</p>;
  }
  if (quote.items.length === 0) {
    return (
      <div className="flex flex-col items-start gap-5">
        <p className="text-lg">{t.emptyCart}</p>
        <Link
          href={`/${locale}/cart`}
          className="inline-flex min-h-13 items-center rounded-sm bg-ink px-7 font-semibold text-white"
        >
          {t.backToCart}
        </Link>
      </div>
    );
  }

  const selected = quote.delivery_methods.find((item) => item.code === method);
  const needsAddress = selected?.kind === "courier";
  const needsZone = (selected?.zones.length ?? 0) > 0;
  const deliveryKnown = Boolean(selected) && (!needsZone || zone !== null);

  const chooseMethod = (code: string) => {
    setMethod(code);
    setZone(null);
    setFieldErrors({});
    void loadQuote({ method: code, zone: null });
  };

  const chooseZone = (value: string) => {
    const next = value ? Number(value) : null;
    setZone(next);
    void loadQuote({ zone: next });
  };

  const chooseAddress = (value: string) => {
    if (value === "new") {
      setAddressId("new");
      setAddress(EMPTY_ADDRESS);
      return;
    }
    const saved = addresses.find((item) => item.id === Number(value));
    if (saved) {
      setAddressId(saved.id);
      setAddress({ ...EMPTY_ADDRESS, ...pickAddress(saved) });
    }
  };

  const applyPromo = async () => {
    setPromo(promoInput);
    await loadQuote({ promo: promoInput });
  };

  const validate = () => {
    const errors: Record<string, string> = {};
    if (!name.trim()) {
      errors.contact_name = t.required;
    }
    if (!selected) {
      errors.delivery_method = t.chooseDelivery;
    }
    if (needsZone && zone === null) {
      errors.delivery_zone = t.chooseRegion;
    }
    if (needsAddress) {
      for (const key of ["city", "street", "house"] as const) {
        if (!address[key].trim()) {
          errors[key] = t.required;
        }
      }
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError("");
    if (!validate()) {
      return;
    }
    setBusy(true);
    idempotencyKey.current ||= newKey();
    const {
      data,
      error: apiError,
      response,
    } = await api.POST("/api/v1/orders", {
      params: { header: { "Idempotency-Key": idempotencyKey.current } },
      body: {
        delivery_method: method,
        delivery_zone: zone,
        payment_method: payment,
        promo_code: quote.promo?.applied ? promo : "",
        contact_name: name,
        phone,
        comment,
        expected_total: quote.total,
        ...(needsAddress ? address : {}),
      },
    });
    if (data) {
      void reloadCart();
      if (data.payment_url) {
        window.location.assign(data.payment_url);
        return;
      }
      router.push(`/${locale}/orders/${data.order.number}?from=checkout`);
      return;
    }
    setBusy(false);
    const body = apiError as {
      error?: { code?: string; fields?: Record<string, string[]> };
    };
    if (body?.error?.fields) {
      setFieldErrors(
        Object.fromEntries(
          Object.entries(body.error.fields).map(([key, value]) => [
            key,
            value[0],
          ]),
        ),
      );
    }
    if (response.status === 409) {
      // Цены или остатки изменились: пересчитываем и даём подтвердить заново с новым ключом.
      idempotencyKey.current = newKey();
      await loadQuote();
    }
    setError(apiErrorMessage(apiError, dict.errors));
  };

  const priceLabel = (
    price: number | null,
    freeFrom: number | null,
    zones: { price: number }[],
  ) => {
    if (price === 0) {
      return t.free;
    }
    if (price === null) {
      const min = Math.min(...zones.map((item) => item.price));
      return min === 0
        ? t.free
        : t.fromPrice.replace("{sum}", formatPrice(min, locale));
    }
    return (
      formatPrice(price, locale) +
      (freeFrom
        ? ` · ${t.freeFrom.replace("{sum}", formatPrice(freeFrom, locale))}`
        : "")
    );
  };

  const errorText = (key: string) =>
    fieldErrors[key] ? (
      <span className="text-[13px] text-brick" role="alert">
        {fieldErrors[key]}
      </span>
    ) : null;

  return (
    <form
      onSubmit={submit}
      noValidate
      className="flex flex-wrap items-start gap-x-12 gap-y-8"
    >
      <div className="flex min-w-0 flex-[3_1_520px] flex-col gap-8">
        {!quote.phone_verified && (
          <div className="flex flex-col items-start gap-3 bg-sand-light p-5">
            <p>{t.phoneRequired}</p>
            <Link
              href={`/${locale}/account`}
              className="font-semibold underline"
            >
              {t.verifyPhone}
            </Link>
          </div>
        )}

        <fieldset className={section}>
          <legend className={sectionTitle}>{t.contact}</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="flex flex-col gap-1.5">
              <span className="text-sm text-graphite">{t.name}</span>
              <input
                className={field}
                value={name}
                onChange={(e) => setName(e.target.value)}
                autoComplete="name"
              />
              {errorText("contact_name")}
            </label>
            <label className="flex flex-col gap-1.5">
              <span className="text-sm text-graphite">{t.phone}</span>
              <input
                className={field}
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                inputMode="tel"
                autoComplete="tel"
              />
              {errorText("phone")}
            </label>
          </div>
        </fieldset>

        <fieldset className={section}>
          <legend className={sectionTitle}>{t.delivery}</legend>
          <div className="flex flex-col gap-2">
            {quote.delivery_methods.map((option) => (
              <label
                key={option.code}
                className={`flex cursor-pointer items-start gap-3 rounded-sm border p-4 ${method === option.code ? "border-ink" : "border-line-strong"}`}
              >
                <input
                  type="radio"
                  name="delivery"
                  className="mt-1 accent-ink"
                  checked={method === option.code}
                  onChange={() => chooseMethod(option.code)}
                />
                <span className="flex flex-1 flex-col">
                  <span className="flex flex-wrap justify-between gap-x-4">
                    <span className="font-medium">{option.name}</span>
                    <span className="text-graphite">
                      {priceLabel(option.price, option.free_from, option.zones)}
                    </span>
                  </span>
                  {option.eta && (
                    <span className="text-[13px] text-graphite">
                      {option.eta}
                    </span>
                  )}
                </span>
              </label>
            ))}
            {errorText("delivery_method")}
          </div>

          {needsZone && (
            <label className="flex flex-col gap-1.5">
              <span className="text-sm text-graphite">{t.region}</span>
              <select
                className={field}
                value={zone ?? ""}
                onChange={(e) => chooseZone(e.target.value)}
              >
                <option value="">{t.chooseRegion}</option>
                {selected?.zones.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name} —{" "}
                    {item.price === 0
                      ? t.free
                      : formatPrice(item.price, locale)}
                  </option>
                ))}
              </select>
              {errorText("delivery_zone")}
            </label>
          )}

          {needsAddress && (
            <div className="flex flex-col gap-4">
              {addresses.length > 0 && (
                <label className="flex flex-col gap-1.5">
                  <span className="text-sm text-graphite">
                    {t.savedAddress}
                  </span>
                  <select
                    className={field}
                    value={addressId}
                    onChange={(e) => chooseAddress(e.target.value)}
                  >
                    {addresses.map((item) => (
                      <option key={item.id} value={item.id}>
                        {[item.label, item.city, item.street, item.house]
                          .filter(Boolean)
                          .join(", ")}
                      </option>
                    ))}
                    <option value="new">{t.newAddress}</option>
                  </select>
                </label>
              )}
              <div className="grid gap-4 sm:grid-cols-6">
                {ADDRESS_FIELDS.map((key) => (
                  <label
                    key={key}
                    className={`flex flex-col gap-1.5 ${key === "street" || key === "landmark" ? "sm:col-span-4" : "sm:col-span-2"}`}
                  >
                    <span className="text-sm text-graphite">
                      {dict.account[key]}
                    </span>
                    <input
                      className={field}
                      value={address[key]}
                      onChange={(e) => {
                        setAddressId("new");
                        setAddress({ ...address, [key]: e.target.value });
                      }}
                    />
                    {errorText(key)}
                  </label>
                ))}
              </div>
            </div>
          )}

          <label className="flex flex-col gap-1.5">
            <span className="text-sm text-graphite">{t.comment}</span>
            <textarea
              className={`${field} h-20 py-2`}
              value={comment}
              maxLength={300}
              onChange={(e) => setComment(e.target.value)}
            />
          </label>
        </fieldset>

        <fieldset className={section}>
          <legend className={sectionTitle}>{t.payment}</legend>
          {(["online", "cash"] as const).map((value) => (
            <label
              key={value}
              className={`flex cursor-pointer items-start gap-3 rounded-sm border p-4 ${payment === value ? "border-ink" : "border-line-strong"}`}
            >
              <input
                type="radio"
                name="payment"
                className="mt-1 accent-ink"
                checked={payment === value}
                onChange={() => setPayment(value)}
              />
              <span className="flex flex-col">
                <span className="font-medium">{t[value]}</span>
                <span className="text-[13px] text-graphite">
                  {t[`${value}Note`]}
                </span>
              </span>
            </label>
          ))}
        </fieldset>
      </div>

      <aside className="flex min-w-0 flex-[2_1_320px] flex-col gap-4 bg-sand-light p-7 lg:sticky lg:top-24">
        <h2 className="text-lg font-semibold">{t.summary}</h2>
        <ul className="flex flex-col gap-3">
          {quote.items.map((item) => (
            <li key={item.variant_id} className="flex gap-3">
              <span className="relative h-18 w-14 shrink-0 bg-sand">
                {item.image && (
                  <Image
                    src={item.image}
                    alt=""
                    fill
                    sizes="56px"
                    className="object-contain p-1"
                  />
                )}
              </span>
              <span className="flex min-w-0 flex-1 flex-col text-sm">
                <span className="truncate font-medium">{item.name}</span>
                <span className="text-graphite">
                  {item.color}
                  {item.size ? ` · ${item.size}` : ""} · {item.quantity} {t.pcs}
                </span>
              </span>
              <span className="text-sm">
                {formatPrice(item.line_total, locale)}
              </span>
            </li>
          ))}
        </ul>
        {quote.unavailable_count > 0 && (
          <p className="text-[13px] text-kraft-dark">
            {t.unavailable.replace("{count}", String(quote.unavailable_count))}
          </p>
        )}

        <div className="flex gap-2">
          <input
            className={`${field} h-11 uppercase`}
            placeholder={t.promo}
            value={promoInput}
            onChange={(e) => setPromoInput(e.target.value)}
            aria-label={t.promo}
          />
          <button
            type="button"
            onClick={() => void applyPromo()}
            disabled={!promoInput.trim()}
            className="h-11 shrink-0 rounded-sm border border-ink px-4 font-medium disabled:opacity-40"
          >
            {t.apply}
          </button>
        </div>
        {quote.promo && (
          <p
            className={`text-[13px] ${quote.promo.applied ? "text-graphite" : "text-brick"}`}
            role="status"
          >
            {quote.promo.applied
              ? `${t.promoApplied}: ${quote.promo.code}`
              : quote.promo.message}
          </p>
        )}

        <dl className="flex flex-col gap-2 border-t border-line-strong pt-4">
          <div className="flex justify-between">
            <dt className="text-graphite">{dict.cart.subtotal}</dt>
            <dd>{formatPrice(quote.subtotal, locale)}</dd>
          </div>
          {quote.discount > 0 && (
            <div className="flex justify-between">
              <dt className="text-graphite">{t.discount}</dt>
              <dd className="text-brick">
                −{formatPrice(quote.discount, locale)}
              </dd>
            </div>
          )}
          <div className="flex justify-between">
            <dt className="text-graphite">{t.delivery}</dt>
            <dd>
              {deliveryKnown
                ? quote.delivery_price === 0
                  ? t.free
                  : formatPrice(quote.delivery_price, locale)
                : t.chooseDelivery}
            </dd>
          </div>
          <div className="mt-1 flex items-baseline justify-between border-t border-ink pt-3">
            <dt className="font-semibold">{dict.cart.total}</dt>
            <dd className="text-2xl font-semibold">
              {formatPrice(quote.total, locale)}
            </dd>
          </div>
        </dl>

        <button
          type="submit"
          disabled={busy || !quote.phone_verified}
          className="h-14 rounded-sm bg-ink text-base font-semibold text-white disabled:opacity-50"
        >
          {busy
            ? t.placing
            : payment === "online"
              ? t.placeOnline
              : t.placeCash}
        </button>
        <p className="text-[12px] text-graphite">{t.agree}</p>
        <p role="alert" className="min-h-5 text-sm text-brick">
          {error}
        </p>
      </aside>
    </form>
  );
}

function pickAddress(address: Address): Partial<AddressFields> {
  return {
    city: address.city,
    street: address.street,
    house: address.house,
    apartment: address.apartment ?? "",
    landmark: address.landmark ?? "",
  };
}
