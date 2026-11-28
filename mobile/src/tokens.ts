import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Keychain from 'react-native-keychain';

/**
 * Токены входа — в Keychain (iOS) и Keystore (Android), не в AsyncStorage.
 * Токен гостя (корзина и избранное до входа) не секретный — в AsyncStorage.
 */
const SERVICE = 'luxury.rise.auth';
const GUEST_KEY = 'rise.guest';

export type Tokens = { access: string; refresh: string };

let cached: Tokens | null | undefined;

export async function loadTokens(): Promise<Tokens | null> {
  if (cached !== undefined) {
    return cached;
  }
  try {
    const entry = await Keychain.getGenericPassword({ service: SERVICE });
    cached = entry ? (JSON.parse(entry.password) as Tokens) : null;
  } catch {
    cached = null;
  }
  return cached;
}

export async function saveTokens(tokens: Tokens | null) {
  cached = tokens;
  if (tokens) {
    await Keychain.setGenericPassword('rise', JSON.stringify(tokens), {
      service: SERVICE,
      accessible: Keychain.ACCESSIBLE.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY,
    });
  } else {
    await Keychain.resetGenericPassword({ service: SERVICE });
  }
}

let guest: string | null | undefined;

export async function loadGuestToken(): Promise<string | null> {
  if (guest === undefined) {
    guest = await AsyncStorage.getItem(GUEST_KEY);
  }
  return guest;
}

export async function saveGuestToken(token: string | null) {
  guest = token;
  if (token) {
    await AsyncStorage.setItem(GUEST_KEY, token);
  } else {
    await AsyncStorage.removeItem(GUEST_KEY);
  }
}
