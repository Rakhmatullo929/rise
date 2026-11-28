"use client";

import { useEffect, useRef, useState } from "react";

import type { Schemas } from "@rise/api-client";

import { SocialButtons } from "@/components/session/social-buttons";
import { useSession } from "@/components/session/session-provider";
import { apiErrorMessage } from "@/lib/browser-api";

export type AuthMode = "login" | "register" | "reset";
type Step = "phone" | "code" | "password";

const input =
  "h-13 w-full rounded-sm border border-line-strong bg-white px-3.5 text-base outline-none focus:border-ink";
const primary = "h-13 w-full rounded-sm bg-ink font-semibold text-white disabled:opacity-60";

function Field({ label, hint, children }: { label: string; hint?: React.ReactNode; children: React.ReactNode }) {
  // Подсказка с кнопкой стоит рядом с подписью, но вне <label>: иначе она попадает в имя поля.
  return (
    <div className="relative flex flex-col gap-1.5">
      {hint && <span className="absolute top-0 right-0 text-[13px]">{hint}</span>}
      <label className="flex flex-col gap-1.5">
        <span className="text-[13px] text-graphite">{label}</span>
        {children}
      </label>
    </div>
  );
}

/** Вход, регистрация (телефон → код из SMS → пароль) и восстановление пароля в одном окне. */
export function AuthDialog({
  initialMode,
  onClose,
  onSignedIn,
}: {
  initialMode: AuthMode;
  onClose: () => void;
  onSignedIn: (user: Schemas["User"]) => void;
}) {
  const { api, dict } = useSession();
  const t = dict.auth;
  const dialog = useRef<HTMLDialogElement>(null);
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [step, setStep] = useState<Step>("phone");
  const [phone, setPhone] = useState("+998 ");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [stepToken, setStepToken] = useState("");
  const [resendAt, setResendAt] = useState(0);
  const [now, setNow] = useState(() => Date.now());
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    dialog.current?.showModal();
  }, []);

  useEffect(() => {
    if (resendAt <= Date.now()) {
      return;
    }
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [resendAt]);

  const switchMode = (next: AuthMode) => {
    setMode(next);
    setStep("phone");
    setError("");
    setCode("");
    setPassword("");
  };

  const run = async <T,>(action: () => Promise<{ data?: T; error?: unknown }>, onData: (data: T) => void) => {
    setBusy(true);
    setError("");
    try {
      const { data, error: apiError } = await action();
      if (data !== undefined) {
        onData(data);
      } else {
        setError(apiErrorMessage(apiError, dict.errors));
      }
    } catch {
      setError(dict.errors.unknown);
    } finally {
      setBusy(false);
    }
  };

  const purpose = mode === "reset" ? "password" : "register";

  const requestCode = () =>
    run(
      () =>
        mode === "reset"
          ? api.POST("/api/v1/auth/password/request-code", { body: { phone } })
          : api.POST("/api/v1/auth/register/request-code", { body: { phone } }),
      (data) => {
        setResendAt(Date.now() + data.resend_in * 1000);
        setNow(Date.now());
        setStep("code");
      },
    );

  const verifyCode = () =>
    run(
      () =>
        purpose === "password"
          ? api.POST("/api/v1/auth/password/verify-code", { body: { phone, code } })
          : api.POST("/api/v1/auth/register/verify-code", { body: { phone, code } }),
      (data) => {
        setStepToken(data.token);
        setStep("password");
      },
    );

  const finish = () =>
    run(
      () =>
        mode === "reset"
          ? api.POST("/api/v1/auth/password/confirm", { body: { token: stepToken, password } })
          : api.POST("/api/v1/auth/register/confirm", { body: { token: stepToken, password, first_name: name } }),
      (data) => onSignedIn(data.user),
    );

  const login = () =>
    run(
      () => api.POST("/api/v1/auth/login", { body: { phone, password } }),
      (data) => onSignedIn(data.user),
    );

  const secondsLeft = Math.max(0, Math.ceil((resendAt - now) / 1000));
  const title = mode === "reset" ? t.resetTitle : mode === "register" ? t.register : t.login;

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      onClick={(event) => event.target === event.currentTarget && dialog.current?.close()}
      className="m-auto w-[min(440px,calc(100vw-24px))] p-0 backdrop:bg-ink/50"
      aria-labelledby="auth-title"
    >
      <div className="flex flex-col gap-4 p-7">
        <div className="flex items-center justify-between">
          <span className="text-xl font-bold tracking-[0.22em]">RISE</span>
          <button type="button" onClick={() => dialog.current?.close()} aria-label={t.close} className="size-11 text-xl">
            ✕
          </button>
        </div>

        {mode !== "reset" && step === "phone" ? (
          <div role="tablist" className="flex gap-7 border-b border-line">
            {(["login", "register"] as const).map((item) => (
              <button
                key={item}
                type="button"
                role="tab"
                aria-selected={mode === item}
                onClick={() => switchMode(item)}
                className={`h-11 text-lg ${mode === item ? "border-b-2 border-ink font-semibold" : "font-medium text-graphite"}`}
              >
                {item === "login" ? t.login : t.register}
              </button>
            ))}
          </div>
        ) : (
          <div className="flex items-center gap-3">
            <button type="button" onClick={() => switchMode(mode === "reset" ? "login" : mode)} className="h-11 font-medium">
              ← {t.back}
            </button>
            <h2 id="auth-title" className="text-lg font-semibold">
              {title}
            </h2>
          </div>
        )}

        <form
          className="flex flex-col gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (mode === "login") {
              void login();
            } else if (step === "phone") {
              void requestCode();
            } else if (step === "code") {
              void verifyCode();
            } else {
              void finish();
            }
          }}
        >
          {step === "phone" && (
            <Field label={t.phone}>
              <input type="tel" autoComplete="tel" required value={phone} onChange={(e) => setPhone(e.target.value)} className={input} />
            </Field>
          )}

          {mode === "login" && (
            <Field
              label={t.password}
              hint={
                <button type="button" onClick={() => switchMode("reset")} className="text-ink underline">
                  {t.forgot}
                </button>
              }
            >
              <input
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className={input}
              />
            </Field>
          )}

          {step === "code" && (
            <>
              <p className="text-graphite">
                {t.codeSent.replace("{phone}", phone)}{" "}
                <button type="button" onClick={() => setStep("phone")} className="text-ink underline">
                  {t.changePhone}
                </button>
              </p>
              <Field label={t.code}>
                <input
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  required
                  autoFocus
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                  className={`${input} text-center text-2xl font-semibold tracking-[0.5em]`}
                />
              </Field>
              {secondsLeft > 0 ? (
                <p className="text-[13px] text-graphite">{t.resendIn.replace("{seconds}", String(secondsLeft))}</p>
              ) : (
                <button type="button" onClick={() => void requestCode()} className="self-start text-[13px] underline">
                  {t.resend}
                </button>
              )}
            </>
          )}

          {step === "password" && (
            <>
              {mode === "register" && (
                <Field label={t.name}>
                  <input autoComplete="given-name" value={name} onChange={(e) => setName(e.target.value)} className={input} />
                </Field>
              )}
              <Field label={mode === "reset" ? t.newPassword : t.password}>
                <input
                  type="password"
                  autoComplete="new-password"
                  minLength={8}
                  required
                  autoFocus
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={t.passwordHint}
                  className={input}
                />
              </Field>
            </>
          )}

          <p role="alert" className="min-h-5 text-sm text-brick">
            {error}
          </p>

          <button type="submit" disabled={busy} className={primary}>
            {mode === "login"
              ? t.submitLogin
              : step === "phone"
                ? t.getCode
                : step === "code"
                  ? t.continue
                  : mode === "reset"
                    ? t.savePassword
                    : t.createAccount}
          </button>
        </form>

        {step === "phone" && mode !== "reset" && (
          <>
            <SocialButtons onSignedIn={onSignedIn} onError={setError} />
            {mode === "register" && <p className="text-[13px] text-graphite">{t.registerNote}</p>}
          </>
        )}
      </div>
    </dialog>
  );
}
