const fs = require('node:fs/promises');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { createHash } = require('node:crypto');
const { root, output } = require('../../lib/paths.cjs');

async function nixPkgConfigPath(version, env) {
  const store = '/nix/store';
  const suffix = `-webkitgtk-${version}+abi=4.1-dev`;
  const outputs = (await fs.readdir(store)).filter(name => name.endsWith(suffix));
  const inputs = new Set(outputs.map(name => path.join(store, name)));
  // Nix development outputs describe the pkg-config dependencies they propagate.
  for (const input of inputs) {
    const propagated = await fs.readFile(path.join(input, 'nix-support/propagated-build-inputs'), 'utf8')
      .catch(error => { if (error.code !== 'ENOENT') throw error; return ''; });
    for (const dependency of propagated.trim().split(/\s+/).filter(Boolean)) inputs.add(dependency);
  }
  const directories = [...inputs].flatMap(input => [path.join(input, 'lib/pkgconfig'), path.join(input, 'share/pkgconfig')]);
  return [env.PKG_CONFIG_PATH, ...directories].filter(Boolean).join(path.delimiter);
}

async function buildSongExtension({ env, version }) {
  const source = path.join(root, 'src/yhwh-sinammon/app/song-embed.c');
  const hash = createHash('sha256').update(await fs.readFile(source)).update(version).update(process.arch).digest('hex').slice(0, 24);
  const cache = output('sinammon', 'web-extensions');
  const directory = path.join(cache, hash);
  if (await fs.stat(path.join(directory, 'song-embed.so')).then(stat => stat.isFile(), () => false)) return directory;

  const flags = buildEnv => spawnSync('pkg-config', ['--cflags', '--libs', 'webkit2gtk-web-extension-4.1'], { env: buildEnv, encoding: 'utf8' });
  let result = flags(env);
  if (result.status !== 0 && await fs.access('/etc/NIXOS').then(() => true, () => false)) {
    const PKG_CONFIG_PATH = await nixPkgConfigPath(version.split('WebKitGTK ').at(-1), env);
    result = flags({ ...env, PKG_CONFIG_PATH });
  }
  if (result.status !== 0) throw new Error('Install pkg-config and the WebKitGTK 4.1 development files for embedded songs.');
  const compilerFlags = (result.stdout.match(/(?:\\.|[^\s\\])+/g) || []).map(flag => flag.replace(/\\(.)/g, '$1'));

  await fs.mkdir(cache, { recursive: true });
  const stage = await fs.mkdtemp(path.join(cache, '.build-'));
  try {
    const compiler = env.CC || 'cc';
    result = spawnSync(compiler, ['-shared', '-fPIC', '-o', path.join(stage, 'song-embed.so'), source, ...compilerFlags], { env, encoding: 'utf8' });
    if (result.status !== 0) throw new Error(result.error?.message || result.stderr.trim() || 'The WebKitGTK song extension could not be built.');
    await fs.rename(stage, directory).catch(error => { if (!['ENOTEMPTY', 'EEXIST'].includes(error.code)) throw error; });
    return directory;
  } finally {
    await fs.rm(stage, { recursive: true, force: true });
  }
}

module.exports = { buildSongExtension };
