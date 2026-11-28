module.exports = {
  preset: '@react-native/jest-preset',
  // Общие пакеты из ../packages берут зависимости из mobile/node_modules — как в metro.config.js.
  modulePaths: ['<rootDir>/node_modules'],
  setupFiles: ['<rootDir>/jest.setup.js'],
  transformIgnorePatterns: [
    'node_modules/(?!((jest-)?react-native|@react-native(-community)?|@react-navigation|openapi-fetch|@callstack)/)',
  ],
};
