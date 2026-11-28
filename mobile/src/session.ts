import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';

import type { Schemas } from '@rise/api-client';
import { isLocale, type Locale } from '@rise/shared';

import { makeApi, setSignedOutHandler, type Api } from './api';
import { dictionaries, type Dictionary } from './i18n';
import { loadTokens, saveGuestToken, saveTokens, type Tokens } from './tokens';

type User = Schemas['User'];

type Session = {
  ready: boolean;
  locale: Locale;
  dict: Dictionary;
  api: Api;
  user: User | null;
  cartCount: number;
  wishlist: Set<string>;
  tryonEnabled: boolean;
  setTryonEnabled: (value: boolean) => void;
  init: () => Promise<void>;
  setLocale: (locale: Locale) => Promise<void>;
  signIn: (body: { user: User; access?: string; refresh?: string }) => Promise<void>;
  signOut: () => Promise<void>;
  setUser: (user: User | null) => void;
  reloadCart: () => Promise<void>;
  setCartCount: (count: number) => void;
  toggleWish: (slug: string) => Promise<void>;
};

const LOCALE_KEY = 'rise.locale';

export const useSession = create<Session>((set, get) => ({
  ready: false,
  locale: 'ru',
  dict: dictionaries.ru,
  api: makeApi('ru'),
  user: null,
  cartCount: 0,
  wishlist: new Set(),
  tryonEnabled: true,
  setTryonEnabled: value => set({ tryonEnabled: value }),

  async init() {
    const saved = await AsyncStorage.getItem(LOCALE_KEY);
    const locale = saved && isLocale(saved) ? saved : 'ru';
    const api = makeApi(locale);
    set({ locale, dict: dictionaries[locale], api });
    setSignedOutHandler(() => set({ user: null }));
    if (await loadTokens()) {
      const me = await api.GET('/api/v1/me').catch(() => null);
      set({ user: me?.data ?? null });
    }
    set({ ready: true });
    void get().reloadCart();
    void reloadWishlist();
  },

  async setLocale(locale) {
    await AsyncStorage.setItem(LOCALE_KEY, locale);
    set({ locale, dict: dictionaries[locale], api: makeApi(locale) });
    if (get().user) {
      await get().api.PATCH('/api/v1/me', { body: { language: locale } });
    }
  },

  async signIn(body) {
    if (body.access && body.refresh) {
      await saveTokens({ access: body.access, refresh: body.refresh } as Tokens);
    }
    // Гостевые корзина, избранное и образы уже переехали в аккаунт на сервере.
    await saveGuestToken(null);
    set({ user: body.user });
    void get().reloadCart();
    void reloadWishlist();
  },

  async signOut() {
    const tokens = await loadTokens();
    if (tokens) {
      await get().api.POST('/api/v1/auth/logout', { body: { refresh: tokens.refresh } }).catch(() => null);
    }
    await saveTokens(null);
    set({ user: null, cartCount: 0, wishlist: new Set() });
  },

  setUser: user => set({ user }),

  async reloadCart() {
    const { data } = await get()
      .api.GET('/api/v1/cart')
      .catch(() => ({ data: undefined }));
    if (data) {
      set({ cartCount: data.count });
    }
  },

  setCartCount: count => set({ cartCount: count }),

  async toggleWish(slug) {
    const { api, wishlist } = get();
    const result = wishlist.has(slug)
      ? await api.DELETE('/api/v1/wishlist/{slug}', { params: { path: { slug } } })
      : await api.POST('/api/v1/wishlist', { body: { product: slug } });
    if (result.data) {
      set({ wishlist: new Set(result.data.map(product => product.slug)) });
    }
  },
}));

async function reloadWishlist() {
  const { data } = await useSession
    .getState()
    .api.GET('/api/v1/wishlist')
    .catch(() => ({ data: undefined }));
  if (data) {
    useSession.setState({ wishlist: new Set(data.map(product => product.slug)) });
  }
}

/** Короткий доступ к текстам на текущем языке. */
export const useDict = () => useSession(state => state.dict);
