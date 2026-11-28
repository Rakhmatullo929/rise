import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';

import type { Schemas } from '@rise/api-client';

import { api } from '../api';
import { colors, minTouchTarget, radius, space, surfaces, text } from '../theme';

type Health = Schemas['Health'];
type State =
  | { kind: 'loading' }
  | { kind: 'loaded'; health: Health }
  | { kind: 'unreachable' };

const SERVICE_LABELS: Record<keyof Health['services'], string> = {
  database: 'База данных',
  cache: 'Кэш',
};

export function HealthCard() {
  const [state, setState] = useState<State>({ kind: 'loading' });

  const load = useCallback(async () => {
    setState({ kind: 'loading' });
    try {
      const { data, error } = await api.GET('/api/v1/health');
      const health = data ?? error;
      setState(health ? { kind: 'loaded', health } : { kind: 'unreachable' });
    } catch {
      setState({ kind: 'unreachable' });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <View style={surfaces.card} accessibilityLabel="Состояние сервиса">
      <Text style={text.caption}>Состояние сервиса</Text>
      {state.kind === 'loading' && <ActivityIndicator style={styles.spinner} color={colors.ink} />}
      {state.kind === 'unreachable' && (
        <Text style={[text.section, styles.title, styles.error]}>API недоступен</Text>
      )}
      {state.kind === 'loaded' && (
        <>
          <Text style={[text.section, styles.title, state.health.status !== 'ok' && styles.error]}>
            {state.health.status === 'ok' ? 'Всё работает' : 'Есть сбой'}
          </Text>
          <Row label="Версия API" value={state.health.version} />
          {(Object.keys(SERVICE_LABELS) as (keyof Health['services'])[]).map(key => (
            <Row
              key={key}
              label={SERVICE_LABELS[key]}
              value={state.health.services[key] === 'ok' ? 'работает' : 'недоступен'}
              failed={state.health.services[key] !== 'ok'}
            />
          ))}
        </>
      )}
      <Pressable
        accessibilityRole="button"
        onPress={load}
        style={({ pressed }) => [styles.button, pressed && styles.pressed]}
      >
        <Text style={styles.buttonText}>Проверить снова</Text>
      </Pressable>
    </View>
  );
}

function Row({ label, value, failed }: { label: string; value: string; failed?: boolean }) {
  return (
    <View style={styles.row}>
      <Text style={[text.body, styles.muted]}>{label}</Text>
      <Text style={[text.body, failed && styles.error]}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  spinner: { marginVertical: space[4] },
  title: { marginTop: space[2], marginBottom: space[2] },
  error: { color: colors.brick },
  muted: { color: colors.graphite },
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: space[3],
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.line,
  },
  button: {
    marginTop: space[3],
    minHeight: minTouchTarget,
    borderRadius: radius.pill,
    backgroundColor: 'rgba(18,17,16,0.05)',
    borderWidth: StyleSheet.hairlineWidth,
    borderColor: 'rgba(18,17,16,0.08)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  pressed: { opacity: 0.7 },
  buttonText: { fontSize: 15, fontWeight: '600', color: colors.ink },
});
