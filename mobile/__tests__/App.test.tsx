import ReactTestRenderer from 'react-test-renderer';

import App from '../App';

jest.mock('../src/api', () => ({
  api: {
    GET: jest.fn().mockResolvedValue({
      data: {
        status: 'ok',
        version: '0.1.0',
        services: { database: 'ok', cache: 'ok' },
      },
    }),
  },
}));

test('показывает бренд и состояние API', async () => {
  let tree: ReactTestRenderer.ReactTestRenderer | undefined;
  await ReactTestRenderer.act(async () => {
    tree = ReactTestRenderer.create(<App />);
  });

  const texts = tree!.root
    .findAll(node => typeof node.props.children === 'string')
    .map(node => node.props.children as string);

  expect(texts).toContain('RISE');
  expect(texts).toContain('Всё работает');
  expect(texts).toContain('+998 50 900 88 58');
});
