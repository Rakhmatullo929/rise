import { createAsyncStoragePersister } from '@tanstack/query-async-storage-persister';
import { QueryClient, useQuery } from '@tanstack/react-query';
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { DefaultTheme, NavigationContainer, type LinkingOptions } from '@react-navigation/native';
import { useEffect } from 'react';
import { Linking, Platform, StatusBar, StyleSheet, Text, View } from 'react-native';
import { initialWindowMetrics, SafeAreaProvider } from 'react-native-safe-area-context';

import { OfflineBanner } from './src/components/OfflineBanner';
import { Button, Loading } from './src/components/ui';
import { APP_VERSION } from './src/config';
import { RootNavigator } from './src/navigation/RootNavigator';
import type { RootStack } from './src/navigation/types';
import { useSession } from './src/session';
import { colors, space, text } from './src/theme';
import { isOlder } from './src/version';

const DAY = 24 * 60 * 60 * 1000;

// Кеш запросов на диске: без сети ранее открытый каталог остаётся виден.
const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 60_000, gcTime: DAY, networkMode: 'offlineFirst', retry: 1 } },
});
const persister = createAsyncStoragePersister({ storage: AsyncStorage, key: 'rise.cache' });

// Ссылки rise://… и https://rise.luxury/<язык>/… открывают нужный экран (push, сообщения, сайт).
const linking: LinkingOptions<RootStack> = {
  prefixes: ['rise://', 'https://rise.luxury', 'https://www.rise.luxury'],
  config: {
    screens: {
      Main: { screens: { Home: '', Catalog: 'catalog', Cart: 'cart', Profile: 'account' } },
      Product: ':lang/product/:slug',
      Category: ':lang/catalog/:category',
      Order: ':lang/orders/:number',
      Orders: ':lang/orders',
      TryOn: ':lang/tryon',
      Looks: 'looks',
    },
  },
};

function Gate() {
  const { ready, init, api, dict, setTryonEnabled } = useSession();
  useEffect(() => {
    void init();
  }, [init]);
  const config = useQuery({
    queryKey: ['app-config'],
    queryFn: async () => (await api.GET('/api/v1/app/config')).data ?? null,
    enabled: ready,
  });
  useEffect(() => {
    if (config.data) {
      setTryonEnabled(config.data.features.tryon);
    }
  }, [config.data, setTryonEnabled]);

  if (!ready) {
    return <Loading />;
  }
  const minimum = Platform.OS === 'ios' ? config.data?.min_version.ios : config.data?.min_version.android;
  if (minimum && isOlder(APP_VERSION, minimum)) {
    const store = Platform.OS === 'ios' ? config.data?.store_url.ios : config.data?.store_url.android;
    return (
      <View style={styles.update}>
        <Text style={text.section}>{dict.app.updateTitle}</Text>
        <Text style={styles.updateText}>{dict.app.updateText}</Text>
        {store ? <Button title={dict.app.updateButton} onPress={() => void Linking.openURL(store)} /> : null}
      </View>
    );
  }
  return (
    <>
      <RootNavigator />
      <OfflineBanner />
    </>
  );
}

export default function App() {
  return (
    <SafeAreaProvider initialMetrics={initialWindowMetrics}>
      <PersistQueryClientProvider client={queryClient} persistOptions={{ persister, maxAge: DAY * 7 }}>
        <NavigationContainer linking={linking} theme={{ ...DefaultTheme, colors: { ...DefaultTheme.colors, background: colors.white } }}>
          <StatusBar barStyle="dark-content" />
          <Gate />
        </NavigationContainer>
      </PersistQueryClientProvider>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  update: { flex: 1, justifyContent: 'center', padding: space[6], gap: space[4], backgroundColor: colors.white },
  updateText: { fontSize: 16, color: colors.graphite },
});
