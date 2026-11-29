// Native Run/Archive must fail if the shared UI cannot be built and copied.
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { isDeepStrictEqual } = require('node:util');
const { root } = require('../../lib/paths.cjs');
const platform = process.argv[2];
const sync = process.argv[3] === 'sync';
if (!['android', 'ios'].includes(platform)) throw new Error('Use prepare.cjs android|ios [sync]');
const source = path.join(root, 'src');
for (const [cwd, ...args] of [
  [root, path.join(source, 'tools/build.cjs'), 'mobile'],
  [source, path.join(path.dirname(require.resolve('@capacitor/cli/package.json')), 'bin/capacitor'), sync ? 'sync' : 'copy', platform],
]) {
  const result = spawnSync(process.execPath, args, { cwd, stdio: 'inherit' });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exit(result.status || 1);
}

// The Capacitor CLI can report a copy error and still return status zero.
const config = require('../../capacitor.config.json');
const web = path.join(source, config.webDir);
const native = path.join(source, config[platform].path, platform === 'android' ? 'app/src/main/assets' : 'App/App');
for (const entry of fs.readdirSync(web, { recursive: true, withFileTypes: true })) {
  if (!entry.isFile()) continue;
  const source = path.join(entry.parentPath, entry.name);
  const relative = path.relative(web, source);
  const target = path.join(native, 'public', relative);
  if (!fs.existsSync(target) || !fs.readFileSync(source).equals(fs.readFileSync(target))) {
    throw new Error(`Capacitor did not copy the current ${platform} asset: ${relative}`);
  }
}
const nativeConfig = JSON.parse(fs.readFileSync(path.join(native, 'capacitor.config.json'), 'utf8'));
for (const name of ['android', 'ios']) delete config[name].buildOptions;
if (platform === 'ios') delete nativeConfig.packageClassList;
if (!isDeepStrictEqual(nativeConfig, config)) {
  throw new Error(`Capacitor did not copy the current ${platform} configuration`);
}
