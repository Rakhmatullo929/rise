import ReactTestRenderer from 'react-test-renderer';
import { Text } from 'react-native';

import { absolute, errorText } from '../src/api';
import { Glass } from '../src/components/Glass';
import { dictionaries } from '../src/i18n';
import { isOlder } from '../src/version';

function shape(value: unknown, prefix = ''): string[] {
  if (value && typeof value === 'object' && !Array.isArray(value)) {
    return Object.entries(value).flatMap(([key, child]) => shape(child, `${prefix}${key}.`));
  }
  return [prefix.slice(0, -1)];
}

test('версии сравниваются по числам', () => {
  expect(isOlder('1.2.9', '1.2.10')).toBe(true);
  expect(isOlder('1.10.0', '1.9.9')).toBe(false);
  expect(isOlder('1.0.0', '1.0.0')).toBe(false);
  expect(isOlder('1.0', '1.0.1')).toBe(true);
});

test('у трёх языков одинаковые ключи текстов', () => {
  const ru = shape(dictionaries.ru).sort();
  expect(shape(dictionaries.uz).sort()).toEqual(ru);
  expect(shape(dictionaries.en).sort()).toEqual(ru);
});

test('ошибки API превращаются в понятный текст', () => {
  const messages = dictionaries.ru.errors as Record<string, string>;
  expect(errorText({ error: { code: 'out_of_stock', message: 'x' } }, messages)).toBe(messages.out_of_stock);
  expect(errorText({ error: { code: 'validation_error', fields: { phone: ['Неверный номер'] } } }, messages)).toBe('Неверный номер');
  expect(errorText({ error: { code: 'new_code', message: 'Сообщение сервера' } }, messages)).toBe('Сообщение сервера');
});

test('ссылки примерочной дополняются адресом API', () => {
  expect(absolute('/api/v1/tryon/files/abc')).toMatch(/^http.*\/api\/v1\/tryon\/files\/abc$/);
  expect(absolute('https://cdn/x.png')).toBe('https://cdn/x.png');
});

test('без Liquid Glass панель остаётся плотной и читаемой', async () => {
  let tree: ReactTestRenderer.ReactTestRenderer | undefined;
  await ReactTestRenderer.act(async () => {
    tree = ReactTestRenderer.create(
      <Glass tone="dark">
        <Text>Корзина</Text>
      </Glass>,
    );
  });
  const style = [tree!.root.findByType(Glass).children[0]].flatMap(node => (typeof node === 'string' ? [] : [node.props.style])).flat(3);
  const background = style.find((item: { backgroundColor?: string }) => item?.backgroundColor)?.backgroundColor;
  expect(background).toBe('rgba(28,26,24,0.94)');
});
