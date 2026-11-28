import { Platform } from 'react-native';

/**
 * Адрес бэкенда. В разработке: симулятор iOS видит компьютер как localhost,
 * эмулятор Android — как 10.0.2.2. Для телефона по Wi-Fi укажите IP компьютера.
 */
const DEV_API_URL = Platform.select({
  android: 'http://10.0.2.2:8000',
  default: 'http://localhost:8000',
});

export const API_URL = __DEV__ ? DEV_API_URL : 'https://rise.luxury';

export const STORE_PHONE = '+998509008858';
