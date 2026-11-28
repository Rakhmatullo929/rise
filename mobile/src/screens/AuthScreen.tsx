import { appleAuth, AppleButton } from '@invertase/react-native-apple-authentication';
import { useNavigation, useRoute, type RouteProp } from '@react-navigation/native';
import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { errorText } from '../api';
import { Header } from '../components/Header';
import { Button, styles as ui } from '../components/ui';
import type { RootStack } from '../navigation/types';
import { useSession } from '../session';
import { colors, space } from '../theme';

type Mode = 'login' | 'register' | 'reset';
type Step = 'phone' | 'code' | 'password';

/** Вход по телефону и паролю, регистрация с кодом из SMS, восстановление пароля, вход с Apple на iOS. */
export function AuthScreen() {
  const { params } = useRoute<RouteProp<RootStack, 'Auth'>>();
  const navigation = useNavigation();
  const { api, dict, signIn } = useSession();
  const insets = useSafeAreaInsets();
  const t = dict.auth;
  const [mode, setMode] = useState<Mode>(params?.mode ?? 'login');
  const [step, setStep] = useState<Step>('phone');
  const [phone, setPhone] = useState('+998 ');
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [token, setToken] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const config = useQuery({ queryKey: ['app-config'], queryFn: async () => (await api.GET('/api/v1/app/config')).data ?? null });
  const appleAvailable = Platform.OS === 'ios' && appleAuth.isSupported && config.data?.features.apple_login;

  const done = async (body: { user: Parameters<typeof signIn>[0]['user']; access?: string; refresh?: string } | undefined, apiError: unknown) => {
    setBusy(false);
    if (body) {
      await signIn(body);
      navigation.goBack();
    } else {
      setError(errorText(apiError, dict.errors));
    }
  };

  const switchMode = (next: Mode) => {
    setMode(next);
    setStep('phone');
    setError('');
  };

  const submit = async () => {
    setError('');
    setBusy(true);
    if (mode === 'login') {
      const { data, error: apiError } = await api.POST('/api/v1/auth/login', { body: { phone, password } });
      return done(data, apiError);
    }
    const base = mode === 'register' ? '/api/v1/auth/register' : '/api/v1/auth/password';
    if (step === 'phone') {
      const { data, error: apiError } = await api.POST(`${base}/request-code` as '/api/v1/auth/register/request-code', { body: { phone } });
      setBusy(false);
      return data ? setStep('code') : setError(errorText(apiError, dict.errors));
    }
    if (step === 'code') {
      const { data, error: apiError } = await api.POST(`${base}/verify-code` as '/api/v1/auth/register/verify-code', { body: { phone, code } });
      setBusy(false);
      if (data) {
        setToken(data.token);
        setStep('password');
      } else {
        setError(errorText(apiError, dict.errors));
      }
      return;
    }
    if (mode === 'register') {
      const { data, error: apiError } = await api.POST('/api/v1/auth/register/confirm', { body: { token, password, first_name: name } });
      return done(data, apiError);
    }
    const { data, error: apiError } = await api.POST('/api/v1/auth/password/confirm', { body: { token, password } });
    return done(data, apiError);
  };

  const apple = async () => {
    try {
      const result = await appleAuth.performRequest({
        requestedOperation: appleAuth.Operation.LOGIN,
        requestedScopes: [appleAuth.Scope.FULL_NAME, appleAuth.Scope.EMAIL],
      });
      if (!result.identityToken) {
        return;
      }
      setBusy(true);
      const { data, error: apiError } = await api.POST('/api/v1/auth/apple', {
        body: {
          identity_token: result.identityToken,
          first_name: result.fullName?.givenName ?? '',
          last_name: result.fullName?.familyName ?? '',
        },
      });
      await done(data, apiError);
    } catch {
      // Покупатель закрыл окно Apple — ничего не делаем.
    }
  };

  const title = mode === 'reset' ? t.resetTitle : mode === 'register' ? t.register : t.login;
  const submitTitle =
    mode === 'login' ? t.submitLogin : step === 'phone' ? t.getCode : step === 'code' ? t.continue : mode === 'register' ? t.createAccount : t.savePassword;

  return (
    <KeyboardAvoidingView style={styles.screen} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <Header title={title} modal />
      <ScrollView contentContainerStyle={[styles.body, { paddingBottom: insets.bottom + space[8] }]} keyboardShouldPersistTaps="handled">
        {mode !== 'reset' ? (
          <View style={styles.tabs} accessibilityRole="tablist">
            {(['login', 'register'] as const).map(item => (
              <Pressable key={item} accessibilityRole="tab" accessibilityState={{ selected: mode === item }} onPress={() => switchMode(item)} style={[styles.tab, mode === item && styles.tabActive]}>
                <Text style={[styles.tabText, mode === item && styles.bold]}>{item === 'login' ? t.login : t.register}</Text>
              </Pressable>
            ))}
          </View>
        ) : null}

        {step === 'phone' || mode === 'login' ? (
          <Field label={t.phone}>
            <TextInput value={phone} onChangeText={setPhone} keyboardType="phone-pad" autoComplete="tel" textContentType="telephoneNumber" style={ui.input} accessibilityLabel={t.phone} />
          </Field>
        ) : null}
        {mode === 'login' ? (
          <Field label={t.password}>
            <TextInput value={password} onChangeText={setPassword} secureTextEntry autoComplete="current-password" textContentType="password" style={ui.input} accessibilityLabel={t.password} />
          </Field>
        ) : null}
        {step === 'code' ? (
          <Field label={t.code}>
            <Text style={styles.muted}>{t.codeSent.replace('{phone}', phone)}</Text>
            <TextInput value={code} onChangeText={value => setCode(value.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={6} autoComplete="sms-otp" textContentType="oneTimeCode" style={ui.input} accessibilityLabel={t.code} />
          </Field>
        ) : null}
        {step === 'password' ? (
          <>
            {mode === 'register' ? (
              <Field label={t.name}>
                <TextInput value={name} onChangeText={setName} autoComplete="name" style={ui.input} accessibilityLabel={t.name} />
              </Field>
            ) : null}
            <Field label={mode === 'reset' ? t.newPassword : t.password}>
              <TextInput value={password} onChangeText={setPassword} secureTextEntry autoComplete="new-password" textContentType="newPassword" placeholder={t.passwordHint} placeholderTextColor={colors.muted} style={ui.input} accessibilityLabel={t.password} />
            </Field>
          </>
        ) : null}

        {error ? (
          <Text accessibilityRole="alert" style={ui.error}>
            {error}
          </Text>
        ) : null}
        <Button title={submitTitle} onPress={() => void submit()} busy={busy} />
        {mode === 'login' ? <Button kind="ghost" title={t.forgot} onPress={() => switchMode('reset')} /> : null}
        {mode === 'register' && step === 'phone' ? <Text style={styles.muted}>{t.registerNote}</Text> : null}

        {appleAvailable && mode !== 'reset' ? (
          <View style={styles.social}>
            <Text style={styles.or}>{t.or}</Text>
            <AppleButton buttonStyle={AppleButton.Style.BLACK} buttonType={AppleButton.Type.SIGN_IN} cornerRadius={2} style={styles.apple} onPress={() => void apple()} />
          </View>
        ) : null}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <View style={styles.field}>
      <Text style={ui.label}>{label}</Text>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  body: { padding: space[4], gap: space[4] },
  tabs: { flexDirection: 'row', gap: space[6], borderBottomWidth: 1, borderColor: colors.line },
  tab: { minHeight: 44, justifyContent: 'center' },
  tabActive: { borderBottomWidth: 2, borderColor: colors.ink },
  tabText: { fontSize: 17, color: colors.graphite },
  bold: { fontWeight: '600', color: colors.ink },
  field: { gap: space[1] },
  muted: { color: colors.graphite, fontSize: 13 },
  social: { gap: space[3], marginTop: space[4] },
  or: { textAlign: 'center', color: colors.graphite },
  apple: { height: 52, width: '100%' },
});
