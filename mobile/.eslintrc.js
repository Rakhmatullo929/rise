module.exports = {
  root: true,
  extends: '@react-native',
  rules: {
    // `void promise` — явная пометка, что результат намеренно не ждём (обработчики нажатий, эффекты).
    'no-void': ['warn', { allowAsStatement: true }],
  },
};
