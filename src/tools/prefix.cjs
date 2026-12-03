const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const { createHash } = require('node:crypto');
const { spawnSync } = require('node:child_process');
const { root, output } = require('../lib/paths.cjs');
const { name, version } = require('../package.json');

const layout = ['bin', 'etc', 'lib', 'share', 'src'];
const ownership = 'var/lib/yhwh/installed.json';
const world = path.join(os.homedir(), 'world');
const sinai = 'mnt/sinai';

async function stat(filename) {
  return fs.lstat(filename).catch(error => {
    if (error.code !== 'ENOENT') throw error;
    return null;
  });
}

async function checkAncestors(target) {
  let current = target;
  while (current !== path.dirname(current)) {
    const entry = await stat(current);
    if (entry && !entry.isDirectory()) throw new Error('Prefix path is not a real directory: ' + current);
    current = path.dirname(current);
  }
}

async function tree(prefix, nested = false) {
  const entries = Object.create(null);
  async function visit(directory) {
    for (const item of await fs.readdir(directory, { withFileTypes: true })) {
      const filename = path.join(directory, item.name);
      const relative = path.relative(prefix, filename);
      if (relative === ownership || (nested && relative === 'mnt')) continue;
      if (item.isSymbolicLink()) entries[relative] = { link: await fs.readlink(filename) };
      else if (item.isDirectory()) {
        entries[relative] = { directory: true };
        await visit(filename);
      } else if (item.isFile()) {
        entries[relative] = { hash: createHash('sha256').update(await fs.readFile(filename)).digest('hex') };
      } else throw new Error('Unexpected entry in prefix: ' + filename);
    }
  }
  if (await stat(prefix)) await visit(prefix);
  return entries;
}

async function record(prefix) {
  const filename = path.join(prefix, ownership);
  const entry = await stat(filename);
  if (!entry) return null;
  if (!entry.isFile()) throw new Error('Invalid ownership file: ' + filename);
  const data = JSON.parse(await fs.readFile(filename, 'utf8'));
  if (data.owner !== name || !data.entries || typeof data.entries !== 'object')
    throw new Error('Unrecognized prefix ownership record: ' + filename);
  return data;
}

function verify(actual, saved, nested = false) {
  const changed = Object.keys(actual).filter(file =>
    !Object.hasOwn(saved.entries, file) || JSON.stringify(actual[file]) !== JSON.stringify(saved.entries[file]));
  for (const file of Object.keys(saved.entries)) {
    if (nested && (file === 'mnt' || file.startsWith('mnt/'))) continue;
    if (!Object.hasOwn(actual, file)) changed.push(file + ' (missing)');
  }
  if (changed.length) throw new Error('Prefix contains unrelated or modified data; preserved: ' + changed.slice(0, 15).join(', '));
}

async function checkMounts() {
  const mounts = path.join(world, 'mnt');
  if (!await stat(mounts)) return false;
  await checkAncestors(mounts);
  if ((await fs.readdir(mounts)).some(entry => entry !== 'sinai'))
    throw new Error('Unrelated mount directories; preserved: ' + mounts);
  const prefix = path.join(world, sinai);
  if (await stat(prefix)) {
    await checkAncestors(prefix);
    const saved = await record(prefix);
    if (!saved) throw new Error('Sinai contains unowned data: ' + prefix);
    verify(await tree(prefix), saved);
  }
  return true;
}

function tar(...args) {
  const result = spawnSync('tar', args, { cwd: root, stdio: 'inherit' });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error('tar failed (' + (result.status ?? result.signal) + ')');
}

async function pack() {
  const archive = output('packages', name + '-' + version + '.tar.gz');
  await fs.mkdir(path.dirname(archive), { recursive: true });
  const stage = await fs.mkdtemp(output('packages', '.pack-'));
  const temporary = path.join(stage, 'prefix.tar.gz');
  try {
    const ignored = ['.DS_Store', '__pycache__', '.pytest_cache', '.venv', '*.egg-info', 'screenshots',
      'lib/shaddai/build', 'lib/shaddai/dist', 'src/yhwh-mobile/android/.gradle', 'src/yhwh-mobile/android/.kotlin',
      'src/yhwh-mobile/android/build', 'src/yhwh-mobile/android/app/build', 'src/yhwh-mobile/android/app/src/main/assets',
      'src/yhwh-mobile/android/capacitor-cordova-android-plugins', 'src/yhwh-mobile/ios/App/App/public',
      'src/yhwh-mobile/ios/capacitor-cordova-ios-plugins'];
    const built = ['default/ui', 'three', 'obsidian/main.js', 'obsidian/styles.css'];
    tar('-czf', temporary, ...ignored.map(file => '--exclude=' + file), ...layout,
      'Makefile', 'README.md', ...built.map(file => path.relative(root, output(file))));
    await fs.rename(temporary, archive);
    return archive;
  } finally {
    await fs.rm(stage, { recursive: true, force: true });
  }
}

async function install(mode, prefix, launchers = []) {
  const nested = prefix === world;
  const actual = await tree(prefix, nested);
  const saved = await record(prefix);
  if (saved) verify(actual, saved, nested);
  else {
    const empty = new Set([...layout, 'var', 'var/lib', 'var/lib/yhwh', 'var/tmp', 'var/tmp/yhwh']);
    if (Object.entries(actual).some(([file, entry]) => !entry.directory || !empty.has(file)))
      throw new Error('Prefix contains unrelated data; choose a dedicated prefix.');
  }
  const keepMounts = nested && await checkMounts();
  const stage = await fs.mkdtemp(path.join(path.dirname(prefix), '.yhwh-install-'));
  const incoming = path.join(stage, 'prefix');
  const backup = path.join(stage, 'previous');
  let backedUp = false;
  try {
    await fs.mkdir(incoming);
    if (mode === 'develop') {
      for (const name of layout) await fs.symlink(path.join(root, name), path.join(incoming, name));
    } else tar('-xzf', await pack(), '-C', incoming);

    const metadata = path.join(incoming, 'var/lib/yhwh');
    await fs.mkdir(metadata, { recursive: true });
    await fs.writeFile(path.join(metadata, 'world'), [name, version, mode].join('\t') + '\n');
    const entries = await tree(incoming, nested);
    await fs.writeFile(path.join(incoming, ownership), JSON.stringify({ owner: name, version, mode, entries, launchers }, null, 2) + '\n');

    // Recheck the existing prefix after preparing the replacement.
    const current = await tree(prefix, nested);
    verify(current, { entries: actual });
    if (await stat(prefix)) {
      await fs.rename(prefix, backup);
      backedUp = true;
    }
    try {
      if (keepMounts) await fs.rename(path.join(backup, 'mnt'), path.join(incoming, 'mnt'));
      await fs.rename(incoming, prefix);
    } catch (error) {
      if (await stat(path.join(incoming, 'mnt'))) await fs.rename(path.join(incoming, 'mnt'), path.join(backup, 'mnt'));
      if (backedUp) {
        await fs.rename(backup, prefix);
        backedUp = false;
      }
      throw error;
    }
    if (backedUp) {
      await fs.rm(backup, { recursive: true });
      backedUp = false;
    }
    console.log(mode + ': ' + prefix + '\nPATH: ' + path.join(prefix, 'bin'));
  } finally {
    if (!backedUp) await fs.rm(stage, { recursive: true, force: true });
    else console.error('Previous installation files are at ' + backup);
  }
}

async function uninstall() {
  if (!await stat(world)) return;
  const saved = await record(world);
  const actual = await tree(world, true);
  if (saved) verify(actual, saved, true);
  else if (Object.keys(actual).length) throw new Error('Unowned data in ~/world; preserved.');
  await checkMounts();
  await fs.rm(world, { recursive: true });
  console.log('Removed ' + world);
}

async function withLock(scope, action) {
  await checkAncestors(scope);
  await fs.mkdir(path.dirname(scope), { recursive: true });
  const lock = path.join(path.dirname(scope), '.' + path.basename(scope) + '.yhwh-lock');
  await fs.mkdir(lock).catch(error => {
    if (error.code === 'EEXIST') throw new Error('Installation already in progress: ' + scope);
    throw error;
  });
  try { await action(); }
  finally { await fs.rmdir(lock); }
}

async function sharedPrefix(command, destination) {
  const prefix = path.resolve(destination || path.join(os.homedir(), '.global'));
  const packageRoot = path.join(prefix, 'lib/yhwh');
  const bin = path.join(prefix, 'bin');
  checkDestination(packageRoot);
  await withLock(prefix, async () => {
    await checkAncestors(packageRoot);
    await checkAncestors(bin);
    const existing = await stat(packageRoot);
    const saved = existing && await record(packageRoot);
    if (existing && !saved) throw new Error('Unowned YHWH package path: ' + packageRoot);

    const previous = (saved?.launchers || []).filter(filename =>
      typeof filename === 'string' && filename !== '.' && filename !== '..' && path.basename(filename) === filename);
    const target = filename => path.relative(bin, path.join(packageRoot, 'bin', filename));
    const exists = filename => stat(path.join(bin, filename));
    const owned = async filename => (await exists(filename))?.isSymbolicLink() &&
      await fs.readlink(path.join(bin, filename)) === target(filename);
    const remove = async filename => {
      if (await owned(filename)) await fs.unlink(path.join(bin, filename));
    };

    if (command === 'uninstall') {
      if (!saved) return;
      verify(await tree(packageRoot), saved);
      for (const filename of previous) await remove(filename);
      await fs.rm(packageRoot, { recursive: true });
      console.log('Removed ' + packageRoot);
      return;
    }

    const commands = (await fs.readdir(path.join(root, 'bin'), { withFileTypes: true }))
      .filter(entry => entry.isFile() || entry.isSymbolicLink()).map(entry => entry.name).sort();
    for (const filename of commands) {
      if (await exists(filename) && !await owned(filename))
        throw new Error('Unrelated executable was preserved: ' + path.join(bin, filename));
    }

    await fs.mkdir(path.dirname(packageRoot), { recursive: true });
    await fs.mkdir(bin, { recursive: true });
    await install(command, packageRoot, commands);
    for (const filename of commands) {
      if (!await owned(filename)) await fs.symlink(target(filename), path.join(bin, filename));
    }
    for (const filename of previous) if (!commands.includes(filename)) await remove(filename);
    console.log('Shared PATH: ' + bin);
  });
}

function checkDestination(prefix) {
  if (prefix === path.parse(prefix).root || prefix === root || prefix.startsWith(root + path.sep) || root.startsWith(prefix + path.sep))
    throw new Error('Installation prefix must be outside the checkout.');
}

async function main([command, destination, layout]) {
  if (command === 'package') { console.log(await pack()); return; }
  if (!['develop', 'install', 'uninstall'].includes(command)) throw new Error('Use make develop, install, uninstall or package.');
  if (layout === 'shared') return sharedPrefix(command, destination);
  if (command === 'uninstall' && destination) throw new Error('Legacy uninstall targets exactly ~/world.');
  const prefix = path.resolve(destination || (command === 'install' ? path.join(world, sinai) : world));
  checkDestination(prefix);
  const scope = prefix.startsWith(world + path.sep) ? world : prefix;
  await checkAncestors(prefix);
  await withLock(scope, async () => {
    await checkAncestors(prefix);
    if (command === 'uninstall') await uninstall();
    else {
      await fs.mkdir(path.dirname(prefix), { recursive: true });
      await install(command, prefix);
    }
  });
}

main(process.argv.slice(2)).catch(error => { console.error('yhwh install: ' + error.message); process.exitCode = 1; });
