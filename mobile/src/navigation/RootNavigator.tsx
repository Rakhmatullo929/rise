import { createBottomTabNavigator, type BottomTabBarProps } from '@react-navigation/bottom-tabs';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { Animated, Platform, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Glass } from '../components/Glass';
import { Icon, type IconName } from '../components/Icon';
import { PressableScale, usePulse, useReducedMotion } from '../motion';
import { AuthScreen } from '../screens/AuthScreen';
import { CartScreen } from '../screens/CartScreen';
import { CatalogScreen } from '../screens/CatalogScreen';
import { CheckoutScreen } from '../screens/CheckoutScreen';
import { HomeScreen } from '../screens/HomeScreen';
import { OrderScreen, OrdersScreen, WishlistScreen } from '../screens/OrdersScreens';
import { ProductScreen } from '../screens/ProductScreen';
import { AddressesScreen, ProfileScreen, SettingsScreen } from '../screens/ProfileScreens';
import { LooksScreen, TryOnScreen } from '../screens/TryOnScreens';
import { useSession } from '../session';
import { colors, space } from '../theme';
import type { RootStack, Tabs } from './types';

const Tab = createBottomTabNavigator<Tabs>();
const Stack = createNativeStackNavigator<RootStack>();

const ICONS: Record<keyof Tabs, IconName> = { Home: 'home', Catalog: 'grid', Cart: 'bag', Profile: 'user' };

/** Нижняя панель — стеклянная капсула, рядом — круглая крафтовая кнопка «Примерочная» (DESIGN.md, раздел 7). */
function GlassTabBar({ state, navigation }: BottomTabBarProps) {
  const insets = useSafeAreaInsets();
  const dict = useSession(s => s.dict);
  const cartCount = useSession(s => s.cartCount);
  const tryonEnabled = useSession(s => s.tryonEnabled);
  const badgeScale = usePulse(cartCount);
  const labels: Record<keyof Tabs, string> = {
    Home: dict.app.tabs.home,
    Catalog: dict.app.tabs.catalog,
    Cart: dict.app.tabs.cart,
    Profile: dict.app.tabs.profile,
  };
  return (
    <View style={[styles.bar, { bottom: insets.bottom + space[2] }]} pointerEvents="box-none">
      <Glass style={styles.capsule}>
        {state.routes.map((route, index) => {
          const focused = state.index === index;
          const name = route.name as keyof Tabs;
          return (
            <PressableScale
              key={route.key}
              scaleTo={0.9}
              accessibilityRole="tab"
              accessibilityState={{ selected: focused }}
              accessibilityLabel={name === 'Cart' && cartCount ? `${labels[name]}: ${cartCount}` : labels[name]}
              onPress={() => navigation.navigate(route.name)}
              style={styles.tab}
            >
              <View>
                <Icon name={ICONS[name]} size={24} color={focused ? colors.ink : colors.graphite} filled={false} />
                {name === 'Cart' && cartCount > 0 ? (
                  <Animated.View style={[styles.count, { transform: [{ scale: badgeScale }] }]}>
                    <Text style={styles.countText}>{cartCount}</Text>
                  </Animated.View>
                ) : null}
              </View>
              <Text style={[styles.label, focused && styles.labelActive]}>{labels[name]}</Text>
            </PressableScale>
          );
        })}
      </Glass>
      {tryonEnabled ? (
        <PressableScale
          scaleTo={0.9}
          accessibilityRole="button"
          accessibilityLabel={dict.app.tabs.tryon}
          onPress={() => navigation.getParent()?.navigate('TryOn')}
        >
          <Glass tone="kraft" interactive style={styles.tryon}>
            <Icon name="shirt" size={26} color={colors.ink} />
          </Glass>
        </PressableScale>
      ) : null}
    </View>
  );
}

function MainTabs() {
  const reduced = useReducedMotion();
  return (
    <Tab.Navigator
      tabBar={props => <GlassTabBar {...props} />}
      // Вкладки сменяются мягким растворением, без сдвига: это одно место, а не переход вглубь.
      screenOptions={{ headerShown: false, animation: reduced ? 'none' : 'fade' }}
    >
      <Tab.Screen name="Home" component={HomeScreen} />
      <Tab.Screen name="Catalog" component={CatalogScreen} />
      <Tab.Screen name="Cart" component={CartScreen} />
      <Tab.Screen name="Profile" component={ProfileScreen} />
    </Tab.Navigator>
  );
}

function SearchScreen() {
  return <CatalogScreen mode="search" />;
}

export function RootNavigator() {
  const reduced = useReducedMotion();
  // Вглубь — сдвиг справа (на iOS системный, с жестом «назад» от любого места экрана, на Android — такой же).
  const push = reduced ? 'fade' : Platform.OS === 'android' ? 'ios_from_right' : 'default';
  return (
    <Stack.Navigator
      screenOptions={{
        headerShown: false,
        contentStyle: { backgroundColor: colors.white },
        statusBarStyle: 'dark',
        animation: push,
        fullScreenGestureEnabled: true,
      }}
    >
      <Stack.Screen name="Main" component={MainTabs} />
      <Stack.Screen name="Product" component={ProductScreen} />
      <Stack.Screen name="Category" component={CatalogScreen} />
      <Stack.Screen name="Search" component={SearchScreen} options={{ animation: reduced ? 'fade' : 'fade_from_bottom' }} />
      <Stack.Screen name="Checkout" component={CheckoutScreen} />
      <Stack.Screen name="Orders" component={OrdersScreen} />
      <Stack.Screen name="Order" component={OrderScreen} />
      <Stack.Screen name="Wishlist" component={WishlistScreen} />
      <Stack.Screen name="Addresses" component={AddressesScreen} />
      <Stack.Screen name="Settings" component={SettingsScreen} />
      <Stack.Screen name="TryOn" component={TryOnScreen} options={{ contentStyle: { backgroundColor: colors.ink }, statusBarStyle: 'light', animation: 'fade' }} />
      <Stack.Screen name="Looks" component={LooksScreen} options={{ contentStyle: { backgroundColor: colors.ink }, statusBarStyle: 'light', animation: 'fade' }} />
      <Stack.Screen name="Auth" component={AuthScreen} options={{ presentation: 'modal' }} />
    </Stack.Navigator>
  );
}

const styles = StyleSheet.create({
  bar: { position: 'absolute', left: space[3], right: space[3], flexDirection: 'row', alignItems: 'center', gap: space[2] },
  capsule: { flex: 1, flexDirection: 'row', borderRadius: 999, paddingVertical: space[2], paddingHorizontal: space[2] },
  tab: { flex: 1, alignItems: 'center', justifyContent: 'center', minHeight: 48, gap: 2 },
  label: { fontSize: 11, color: colors.graphite },
  labelActive: { color: colors.ink, fontWeight: '600' },
  count: { position: 'absolute', top: -4, right: -10, minWidth: 18, height: 18, borderRadius: 9, backgroundColor: colors.ink, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 4 },
  countText: { color: colors.white, fontSize: 11, fontWeight: '700' },
  tryon: { width: 64, height: 64, borderRadius: 32, alignItems: 'center', justifyContent: 'center' },
});
