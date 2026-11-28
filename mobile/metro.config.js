const path = require('path');
const { getDefaultConfig, mergeConfig } = require('@react-native/metro-config');

/**
 * Приложение живёт в монорепозитории: общие пакеты лежат в ../packages
 * и подключены через "file:" ссылки в package.json.
 * Все зависимости берутся только из mobile/node_modules — так в бандл
 * не попадёт второй экземпляр React из node_modules корня.
 *
 * @type {import('@react-native/metro-config').MetroConfig}
 */
const projectRoot = __dirname;

const config = {
  watchFolders: [path.resolve(projectRoot, '../packages')],
  resolver: {
    nodeModulesPaths: [path.resolve(projectRoot, 'node_modules')],
    disableHierarchicalLookup: true,
  },
};

module.exports = mergeConfig(getDefaultConfig(projectRoot), config);
