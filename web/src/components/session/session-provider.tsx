"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import type { Schemas } from "@rise/api-client";
import type { Locale } from "@rise/shared";

import { AuthDialog, type AuthMode } from "@/components/session/auth-dialog";
import { browserApi, hasSession } from "@/lib/browser-api";
import type { Dictionary } from "@/lib/dictionaries";

type User = Schemas["User"];

type SessionValue = {
  locale: Locale;
  dict: Dictionary;
  api: ReturnType<typeof browserApi>;
  ready: boolean;
  user: User | null;
  cartCount: number;
  wishlist: Set<string>;
  setUser: (user: User | null) => void;
  setCart: (cart: Schemas["Cart"]) => void;
  reloadCart: () => Promise<void>;
  toggleWish: (slug: string) => Promise<void>;
  openAuth: (mode?: AuthMode) => void;
  logout: () => Promise<void>;
};

const SessionContext = createContext<SessionValue | null>(null);

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) {
    throw new Error("useSession вне SessionProvider");
  }
  return value;
}

/** Покупатель, счётчики корзины и избранного. Страницы кешируются, поэтому всё личное грузится в браузере. */
export function SessionProvider({ locale, dict, children }: { locale: Locale; dict: Dictionary; children: React.ReactNode }) {
  const api = useMemo(() => browserApi(locale), [locale]);
  const [ready, setReady] = useState(false);
  const [user, setUser] = useState<User | null>(null);
  const [cartCount, setCartCount] = useState(0);
  const [wishlist, setWishlist] = useState<Set<string>>(new Set());
  const [authMode, setAuthMode] = useState<AuthMode | null>(null);

  const setCart = useCallback((cart: Schemas["Cart"]) => setCartCount(cart.count), []);

  const reloadCart = useCallback(async () => {
    const { data } = await api.GET("/api/v1/cart");
    if (data) {
      setCartCount(data.count);
    }
  }, [api]);

  const reloadWishlist = useCallback(async () => {
    const { data } = await api.GET("/api/v1/wishlist");
    if (data) {
      setWishlist(new Set(data.map((product) => product.slug)));
    }
  }, [api]);

  const loadAll = useCallback(async () => {
    const me = hasSession() ? await api.GET("/api/v1/me") : null;
    setUser(me?.data ?? null);
    await Promise.all([reloadCart(), reloadWishlist()]);
    setReady(true);
  }, [api, reloadCart, reloadWishlist]);

  useEffect(() => {
    // Синхронизация с сервером при открытии страницы: данные приходят асинхронно.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadAll();
  }, [loadAll]);

  const toggleWish = useCallback(
    async (slug: string) => {
      const result = wishlist.has(slug)
        ? await api.DELETE("/api/v1/wishlist/{slug}", { params: { path: { slug } } })
        : await api.POST("/api/v1/wishlist", { body: { product: slug } });
      if (result.data) {
        setWishlist(new Set(result.data.map((product) => product.slug)));
      }
    },
    [api, wishlist],
  );

  const logout = useCallback(async () => {
    await api.POST("/api/v1/auth/logout", { body: {} });
    setUser(null);
    await Promise.all([reloadCart(), reloadWishlist()]);
  }, [api, reloadCart, reloadWishlist]);

  const value: SessionValue = {
    locale,
    dict,
    api,
    ready,
    user,
    cartCount,
    wishlist,
    setUser,
    setCart,
    reloadCart,
    toggleWish,
    openAuth: (mode = "login") => setAuthMode(mode),
    logout,
  };

  return (
    <SessionContext.Provider value={value}>
      {children}
      {authMode && (
        <AuthDialog
          initialMode={authMode}
          onClose={() => setAuthMode(null)}
          onSignedIn={async (signedIn) => {
            setUser(signedIn);
            setAuthMode(null);
            await Promise.all([reloadCart(), reloadWishlist()]);
          }}
        />
      )}
    </SessionContext.Provider>
  );
}
