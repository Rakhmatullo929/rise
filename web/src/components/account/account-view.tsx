"use client";

import { useRouter } from "next/navigation";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import type { Schemas } from "@rise/api-client";
import { formatPhone, LOCALE_LABELS, LOCALES, type Locale } from "@rise/shared";

import { useSession } from "@/components/session/session-provider";
import { apiErrorMessage } from "@/lib/browser-api";

type Address = Schemas["Address"];
type AddressForm = Omit<Address, "id">;

const input = "h-12 w-full rounded-sm border border-line-strong bg-white px-3 outline-none focus:border-ink";
const button = "inline-flex h-12 items-center justify-center rounded-sm px-6 font-semibold";
const EMPTY: AddressForm = {
  label: "",
  city: "Бухара",
  street: "",
  house: "",
  apartment: "",
  landmark: "",
  comment: "",
  is_default: false,
};

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="border-t border-ink py-6">
      <h2 className="mb-4 text-xl font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function Labeled({ label, children, wide }: { label: string; children: React.ReactNode; wide?: boolean }) {
  return (
    <label className={`flex flex-col gap-1.5 ${wide ? "sm:col-span-2" : ""}`}>
      <span className="text-[13px] text-graphite">{label}</span>
      {children}
    </label>
  );
}

function PhoneVerify() {
  const { api, dict, setUser } = useSession();
  const [phone, setPhone] = useState("+998 ");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");

  return (
    <form
      className="mt-3 flex flex-wrap items-end gap-3"
      onSubmit={async (event) => {
        event.preventDefault();
        setError("");
        if (!sent) {
          const { data, error: apiError } = await api.POST("/api/v1/me/phone/request-code", { body: { phone } });
          if (data) setSent(true);
          else setError(apiErrorMessage(apiError, dict.errors));
          return;
        }
        const { data, error: apiError } = await api.POST("/api/v1/me/phone/confirm", { body: { phone, code } });
        if (data) setUser(data.user);
        else setError(apiErrorMessage(apiError, dict.errors));
      }}
    >
      <Labeled label={dict.auth.phone}>
        <input type="tel" value={phone} onChange={(e) => setPhone(e.target.value)} disabled={sent} className={input} />
      </Labeled>
      {sent && (
        <Labeled label={dict.auth.code}>
          <input inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} className={input} />
        </Labeled>
      )}
      <button type="submit" className={`${button} bg-ink text-white`}>
        {sent ? dict.auth.continue : dict.auth.getCode}
      </button>
      <p role="alert" className="w-full text-sm text-brick">
        {error}
      </p>
    </form>
  );
}

function Addresses() {
  const { api, dict } = useSession();
  const t = dict.account;
  const [items, setItems] = useState<Address[]>([]);
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [form, setForm] = useState<AddressForm>(EMPTY);
  const [error, setError] = useState("");

  const load = async () => {
    const { data } = await api.GET("/api/v1/me/addresses");
    setItems(data ?? []);
  };

  useEffect(() => {
    void api.GET("/api/v1/me/addresses").then(({ data }) => setItems(data ?? []));
  }, [api]);

  const save = async () => {
    const result =
      editing === "new"
        ? await api.POST("/api/v1/me/addresses", { body: form })
        : await api.PATCH("/api/v1/me/addresses/{id}", { params: { path: { id: editing as number } }, body: form });
    // Ошибки проверки полей приходят с кодом 400; в схеме они не описаны отдельно.
    const failure = (result as { error?: unknown }).error;
    if (failure) {
      setError(apiErrorMessage(failure, dict.errors));
      return;
    }
    setEditing(null);
    await load();
  };

  const field = (key: keyof AddressForm, label: string, wide = false) => (
    <Labeled label={label} wide={wide}>
      <input value={String(form[key] ?? "")} onChange={(e) => setForm({ ...form, [key]: e.target.value })} className={input} />
    </Labeled>
  );

  return (
    <>
      {items.length === 0 && editing === null && <p className="text-graphite">{t.noAddresses}</p>}
      <ul className="flex flex-col">
        {items.map((address) => (
          <li key={address.id} className="flex flex-wrap items-center justify-between gap-3 border-b border-line py-3">
            <span>
              {[address.city, address.street, address.house, address.apartment && `кв. ${address.apartment}`].filter(Boolean).join(", ")}
              {address.is_default && <span className="ml-2 bg-sand px-2 py-0.5 text-xs font-semibold">{t.default}</span>}
            </span>
            <span className="flex gap-4 text-sm">
              {!address.is_default && (
                <button type="button" className="underline" onClick={async () => {
                  await api.PATCH("/api/v1/me/addresses/{id}", { params: { path: { id: address.id } }, body: { is_default: true } });
                  await load();
                }}>
                  {t.makeDefault}
                </button>
              )}
              <button type="button" className="underline" onClick={() => { setForm(address); setEditing(address.id); }}>
                {t.edit}
              </button>
              <button type="button" className="text-brick underline" onClick={async () => {
                await api.DELETE("/api/v1/me/addresses/{id}", { params: { path: { id: address.id } } });
                await load();
              }}>
                {t.delete}
              </button>
            </span>
          </li>
        ))}
      </ul>
      {editing === null ? (
        <button type="button" onClick={() => { setForm(EMPTY); setEditing("new"); }} className={`${button} mt-4 border border-ink`}>
          {t.addAddress}
        </button>
      ) : (
        <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); void save(); }}>
          {field("city", t.city)}
          {field("street", t.street)}
          {field("house", t.house)}
          {field("apartment", t.apartment)}
          {field("landmark", t.landmark, true)}
          {field("comment", t.comment, true)}
          <p role="alert" className="text-sm text-brick sm:col-span-2">{error}</p>
          <div className="flex gap-3 sm:col-span-2">
            <button type="submit" className={`${button} bg-ink text-white`}>{t.save}</button>
            <button type="button" onClick={() => setEditing(null)} className={`${button} border border-line-strong`}>{t.cancel}</button>
          </div>
        </form>
      )}
    </>
  );
}

export function AccountView() {
  const { api, dict, ready, user, setUser, openAuth, logout, locale } = useSession();
  const [deleteError, setDeleteError] = useState("");
  const router = useRouter();
  const t = dict.account;
  const confirm = useRef<HTMLDialogElement>(null);
  const [profile, setProfile] = useState({ first_name: "", last_name: "", email: "", language: locale as Locale });
  const [saved, setSaved] = useState("");

  useEffect(() => {
    if (user) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setProfile({
        first_name: user.first_name ?? "",
        last_name: user.last_name ?? "",
        email: user.email ?? "",
        language: (user.language ?? locale) as Locale,
      });
    }
  }, [user, locale]);

  if (!ready) {
    return null;
  }
  if (!user) {
    return (
      <div className="flex flex-col items-start gap-4">
        <p>{t.loginRequired}</p>
        <button type="button" onClick={() => openAuth("login")} className={`${button} bg-ink text-white`}>
          {dict.auth.login}
        </button>
      </div>
    );
  }

  return (
    <div>
      <Link href={`/${locale}/orders`} className="mb-6 flex items-center justify-between bg-sand-light px-5 py-4 font-semibold">
        {t.orders}
        <span aria-hidden>→</span>
      </Link>
      <Section title={t.profile}>
        <form
          className="grid gap-3 sm:grid-cols-2"
          onSubmit={async (event) => {
            event.preventDefault();
            const { data } = await api.PATCH("/api/v1/me", { body: profile });
            if (data) {
              setUser(data);
              setSaved(t.saved);
            }
          }}
        >
          <Labeled label={t.firstName}>
            <input value={profile.first_name} onChange={(e) => setProfile({ ...profile, first_name: e.target.value })} className={input} />
          </Labeled>
          <Labeled label={t.lastName}>
            <input value={profile.last_name} onChange={(e) => setProfile({ ...profile, last_name: e.target.value })} className={input} />
          </Labeled>
          <Labeled label={t.email}>
            <input type="email" value={profile.email} onChange={(e) => setProfile({ ...profile, email: e.target.value })} className={input} />
          </Labeled>
          <Labeled label={t.language}>
            <select value={profile.language} onChange={(e) => setProfile({ ...profile, language: e.target.value as Locale })} className={input}>
              {LOCALES.map((item) => (
                <option key={item} value={item}>
                  {LOCALE_LABELS[item]}
                </option>
              ))}
            </select>
          </Labeled>
          <div className="flex items-center gap-4 sm:col-span-2">
            <button type="submit" className={`${button} bg-ink text-white`}>
              {t.save}
            </button>
            <span role="status" className="text-sm text-graphite">
              {saved}
            </span>
          </div>
        </form>
      </Section>

      <Section title={t.phone}>
        {user.phone ? <p className="text-lg">{formatPhone(user.phone)}</p> : <p className="text-kraft-dark">{t.phoneMissing}</p>}
        {!user.phone && <PhoneVerify />}
        {user.providers.length > 0 && (
          <p className="mt-3 text-sm text-graphite">
            {t.logins}: {user.providers.map((provider) => (provider === "google" ? "Google" : "Telegram")).join(", ")}
          </p>
        )}
      </Section>

      <Section title={t.addresses}>
        <Addresses />
      </Section>

      <section className="flex flex-wrap gap-3 border-t border-ink py-6">
        <button type="button" onClick={() => void logout().then(() => router.push(`/${locale}`))} className={`${button} border border-ink`}>
          {dict.auth.logout}
        </button>
        <button type="button" onClick={() => confirm.current?.showModal()} className={`${button} text-brick underline`}>
          {t.deleteAccount}
        </button>
      </section>

      <dialog ref={confirm} className="m-auto w-[min(440px,calc(100vw-24px))] p-7 backdrop:bg-ink/50">
        <p>{t.deleteConfirm}</p>
        <div className="mt-6 flex gap-3">
          <button
            type="button"
            onClick={async () => {
              const { error: apiError } = await api.DELETE("/api/v1/me");
              if (apiError) {
                setDeleteError(apiErrorMessage(apiError, dict.errors));
                return;
              }
              setUser(null);
              confirm.current?.close();
              router.push(`/${locale}`);
            }}
            className={`${button} bg-brick text-white`}
          >
            {t.confirmDelete}
          </button>
          <button type="button" onClick={() => confirm.current?.close()} className={`${button} border border-line-strong`}>
            {t.cancel}
          </button>
        </div>
        <p role="alert" className="mt-3 text-sm text-brick">
          {deleteError}
        </p>
      </dialog>
    </div>
  );
}
