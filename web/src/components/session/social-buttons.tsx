"use client";

import { useEffect, useRef, useState } from "react";

import type { Schemas } from "@rise/api-client";

import { useSession } from "@/components/session/session-provider";
import { apiErrorMessage } from "@/lib/browser-api";

type Providers = Schemas["Providers"];

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (options: { client_id: string; callback: (response: { credential: string }) => void }) => void;
          renderButton: (element: HTMLElement, options: Record<string, unknown>) => void;
        };
      };
    };
    onRiseTelegramAuth?: (user: Record<string, string | number>) => void;
  }
}

function loadScript(src: string, attributes: Record<string, string> = {}, parent: HTMLElement = document.head) {
  return new Promise<void>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.async = true;
    Object.entries(attributes).forEach(([key, value]) => script.setAttribute(key, value));
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(src));
    parent.appendChild(script);
  });
}

/** Кнопки Google и Telegram. Показываются, только если вход настроен на бэкенде. */
export function SocialButtons({
  onSignedIn,
  onError,
}: {
  onSignedIn: (user: Schemas["User"]) => void;
  onError: (message: string) => void;
}) {
  const { api, dict, locale } = useSession();
  const [providers, setProviders] = useState<Providers | null>(null);
  const googleBox = useRef<HTMLDivElement>(null);
  const telegramBox = useRef<HTMLDivElement>(null);

  useEffect(() => {
    void api.GET("/api/v1/auth/providers").then(({ data }) => data && setProviders(data));
  }, [api]);

  useEffect(() => {
    const clientId = providers?.google_client_id;
    if (!clientId || !googleBox.current) {
      return;
    }
    const box = googleBox.current;
    void loadScript("https://accounts.google.com/gsi/client").then(() => {
      window.google?.accounts.id.initialize({
        client_id: clientId,
        callback: async ({ credential }) => {
          const { data, error } = await api.POST("/api/v1/auth/google", { body: { id_token: credential } });
          if (data) onSignedIn(data.user);
          else onError(apiErrorMessage(error, dict.errors));
        },
      });
      window.google?.accounts.id.renderButton(box, { theme: "outline", size: "large", shape: "pill", width: 380, locale });
    });
  }, [providers, api, dict.errors, locale, onError, onSignedIn]);

  useEffect(() => {
    const bot = providers?.telegram_bot;
    if (!bot || !telegramBox.current) {
      return;
    }
    window.onRiseTelegramAuth = async (user) => {
      const { data, error } = await api.POST("/api/v1/auth/telegram", {
        body: user as unknown as Schemas["TelegramLoginRequest"],
      });
      if (data) onSignedIn(data.user);
      else onError(apiErrorMessage(error, dict.errors));
    };
    const box = telegramBox.current;
    box.replaceChildren();
    void loadScript(
      "https://telegram.org/js/telegram-widget.js?22",
      { "data-telegram-login": bot, "data-size": "large", "data-radius": "26", "data-onauth": "onRiseTelegramAuth(user)", "data-request-access": "write" },
      box,
    );
  }, [providers, api, dict.errors, onError, onSignedIn]);

  if (!providers?.google_client_id && !providers?.telegram_bot) {
    return null;
  }
  return (
    <div className="flex flex-col items-center gap-3">
      <div className="flex w-full items-center gap-3 text-[13px] text-graphite">
        <span className="h-px flex-1 bg-line" />
        {dict.auth.or}
        <span className="h-px flex-1 bg-line" />
      </div>
      {providers.google_client_id && <div ref={googleBox} aria-label={dict.auth.google} />}
      {providers.telegram_bot && <div ref={telegramBox} aria-label={dict.auth.telegram} />}
    </div>
  );
}
