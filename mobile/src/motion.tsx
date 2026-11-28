import { useEffect, useRef, useState, type ReactNode } from 'react';
import {
  AccessibilityInfo,
  Animated,
  Easing,

  LayoutAnimation,
  Pressable,
  type ImageProps,
  type PressableProps,
  type StyleProp,
  type ViewStyle,
} from 'react-native';

/**
 * Движение в приложении: короткое, с замедлением в конце, и выключается системной настройкой
 * «Уменьшить движение» (iOS) / «Удалить анимацию» (Android).
 */
export const DURATION = { fast: 160, base: 240, slow: 360 };
const EASE_OUT = Easing.bezier(0.22, 1, 0.36, 1);

let reduceMotion = false;
void AccessibilityInfo.isReduceMotionEnabled().then(value => {
  reduceMotion = value;
});
AccessibilityInfo.addEventListener('reduceMotionChanged', value => {
  reduceMotion = value;
});

export function useReducedMotion() {
  const [value, setValue] = useState(reduceMotion);
  useEffect(() => {
    const sub = AccessibilityInfo.addEventListener('reduceMotionChanged', setValue);
    void AccessibilityInfo.isReduceMotionEnabled().then(setValue);
    return () => sub.remove();
  }, []);
  return value;
}

/** Плавная перестройка списка перед изменением данных: удаление из корзины, смена количества, открытие блока. */
export function animateLayout() {
  if (!reduceMotion) {
    LayoutAnimation.configureNext({
      duration: DURATION.base,
      create: { type: 'easeInEaseOut', property: 'opacity' },
      update: { type: 'easeInEaseOut' },
      delete: { type: 'easeInEaseOut', property: 'opacity' },
    });
  }
}

const AnimatedPressable = Animated.createAnimatedComponent(Pressable);

/** Нажимаемый элемент, который слегка «проседает» под пальцем и пружинит обратно. Один слой: раскладка не меняется. */
export function PressableScale({
  children,
  style,
  scaleTo = 0.97,
  ...props
}: Omit<PressableProps, 'style'> & { children: ReactNode; style?: StyleProp<ViewStyle>; scaleTo?: number }) {
  const scale = useRef(new Animated.Value(1)).current;
  const to = (value: number) => {
    if (reduceMotion) {
      return;
    }
    Animated.spring(scale, { toValue: value, useNativeDriver: true, speed: 40, bounciness: value === 1 ? 6 : 0 }).start();
  };
  return (
    <AnimatedPressable
      {...props}
      style={[style, { transform: [{ scale }] }]}
      onPressIn={event => {
        to(scaleTo);
        props.onPressIn?.(event);
      }}
      onPressOut={event => {
        to(1);
        props.onPressOut?.(event);
      }}
    >
      {children}
    </AnimatedPressable>
  );
}

/** Фото проявляется, когда загрузилось, а не появляется рывком. */
export function FadeImage(props: ImageProps) {
  const opacity = useRef(new Animated.Value(reduceMotion ? 1 : 0)).current;
  return (
    <Animated.Image
      {...props}
      style={[props.style as object, { opacity }]}
      onLoad={event => {
        Animated.timing(opacity, { toValue: 1, duration: DURATION.slow, easing: EASE_OUT, useNativeDriver: true }).start();
        props.onLoad?.(event);
      }}
    />
  );
}

/** Содержимое мягко появляется снизу при первом показе (например, сообщение «Добавлено в корзину»). */
export function RiseIn({ children, style, delay = 0 }: { children: ReactNode; style?: StyleProp<ViewStyle>; delay?: number }) {
  const progress = useRef(new Animated.Value(reduceMotion ? 1 : 0)).current;
  useEffect(() => {
    Animated.timing(progress, { toValue: 1, duration: DURATION.base, delay, easing: EASE_OUT, useNativeDriver: true }).start();
  }, [progress, delay]);
  const translateY = progress.interpolate({ inputRange: [0, 1], outputRange: [8, 0] });
  return <Animated.View style={[style, { opacity: progress, transform: [{ translateY }] }]}>{children}</Animated.View>;
}

/** Короткий «толчок» при изменении значения — счётчик корзины. */
export function usePulse(value: unknown) {
  const scale = useRef(new Animated.Value(1)).current;
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    if (reduceMotion) {
      return;
    }
    Animated.sequence([
      Animated.timing(scale, { toValue: 1.3, duration: 120, easing: EASE_OUT, useNativeDriver: true }),
      Animated.spring(scale, { toValue: 1, useNativeDriver: true, speed: 20, bounciness: 12 }),
    ]).start();
  }, [value, scale]);
  return scale;
}

