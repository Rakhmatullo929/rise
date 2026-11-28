export type Tabs = {
  Home: undefined;
  Catalog: { category?: string } | undefined;
  Cart: undefined;
  Profile: undefined;
};

import type { NavigatorScreenParams } from '@react-navigation/native';

export type RootStack = {
  Main: NavigatorScreenParams<Tabs> | undefined;
  Product: { slug: string; color?: string };
  Category: { category: string; title?: string };
  Search: undefined;
  Checkout: undefined;
  Orders: undefined;
  Order: { number: string };
  Wishlist: undefined;
  Addresses: undefined;
  Settings: undefined;
  Auth: { mode?: 'login' | 'register' } | undefined;
  TryOn: { slug?: string; color?: string } | undefined;
  Looks: undefined;
};
