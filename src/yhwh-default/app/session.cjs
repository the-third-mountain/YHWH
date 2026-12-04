const ui = require('../../lib/text.cjs').text(require('../../../etc/default/text-main.json'));
const fs = require('node:fs/promises');
const { watch, constants } = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { spawn } = require('node:child_process');
const { pathToFileURL } = require('node:url');
const files = require('../../lib/files.cjs');
const { ruleFile, feedbackFile, languageRuleLine, languageFeedbackLine } = require('../../lib/editor-language.mjs');
const { resolveConfig, configLocations, userDirectory, saveSettings, ancestors, settingsFile } = require('./config.cjs');
const keys = require('../../lib/keys.cjs');
const { freeEnergy, levelAt } = require('../../lib/levels.cjs');
const { mail } = require('./mail.cjs');
const { chat, guestChat } = require('./chat.cjs');
const { isSamuelRuntime } = require('../../lib/runtime-mode.cjs');
const { publish } = require('../../lib/prompt-cli.cjs');
const { userPrefix, initPrefix, installPath } = require('../../lib/user-prefix.cjs');
const { installPaths } = require('../../lib/installation.cjs');
const { bshrcStatus, installBshrc } = require('../../lib/bshrc.cjs');
const paths = require('../../lib/paths.cjs');
const tabAnchor = require('../../lib/tab-anchor.cjs');
const { openWindow } = require('../../lib/tab-sessions.cjs');
const folderMenu = require('./folder-menu.cjs');
const universes = require('../../lib/universes.cjs');
const { universeName } = require('../../lib/universe-seeds.cjs');
const { firstRoot } = require('./exodus.cjs');
const { ghosttyAppearance } = require('./terminal-appearance.cjs');

const root = path.join(__dirname, '..');
const worlds = require('./worlds.cjs');

async function executableNames(directory, resolve = filename => filename) {
  const entries = await fs.readdir(directory, { withFileTypes: true }).catch(error => {
    if (['ENOENT', 'ENOTDIR'].includes(error.code)) return [];
    throw error;
  });
  const names = await Promise.all(entries.map(async entry => {
    if (!entry.isFile() && !entry.isSymbolicLink()) return null;
    try {
      const filename = await resolve(path.join(directory, entry.name));
      await fs.access(filename, constants.X_OK);
      if (entry.isFile() || (await fs.stat(filename)).isFile()) return entry.name;
    } catch {}
    return null;
  }));
  return names.filter(Boolean).sort((a, b) => a.localeCompare(b));
}

module.exports = function createSession(platform, { profile, interfaceName, mediaURL = filename => pathToFileURL(filename).href }) {
  const three = interfaceName === 'three';
  const { handle, send, shell, clipboard } = platform;
  const configOptions = three ? { variant: 'three' } : {};
  const verses = require('../../lib/verses.cjs').createVerseStore({ stateDirectory: profile });
  let host, samuel = false, loaded = false, quitting = false;
  const focuses = new Map();
  let windowSession, activeTab;
  let tabOrder = [];

  function publishTabs() {
    if (!windowSession) return;
    const order = new Set([...tabOrder, ...focuses.keys()]);
    const rows = [...order].flatMap(id => {
      const focus = focuses.get(id);
      return focus?.anchor ? [{
        id, cwd: focus.cwd, anchor: focus.anchor.filename, ...(focus.guest && { root: focus.guest.cwd }),
      }] : [];
    });
    try { windowSession.update(rows, activeTab); }
    catch (error) { process.stderr.write(`yhwh: ${error.message}\n`); }
  }
  const terminals = new Map();
  const pendingOpens = [];
  const configCache = new Map();
  const conversations = new Map();
  function flag(argv, name) { const inline = argv.find(arg => arg.startsWith(`${name}=`)); if (inline) return inline.slice(name.length + 1); const index = argv.indexOf(name); return index < 0 ? null : argv[index + 1]; }
  const defaultDirectory = async () => (await resolveConfig(path.parse(os.homedir()).root, { ...configOptions, globalOnly: true })).values.default_directory;
  async function request(argv, cwd = process.cwd(), configured) {
    let filename = flag(argv, '--open') || flag(argv, '--cwd') || (three && (flag(argv, '--root') || process.env.YHWH_THREE_OPEN));
    let warning;
    if (!filename && argv.includes('--desktop-launch')) {
      const value = configured ?? await defaultDirectory();
      const home = os.homedir();
      filename = path.resolve(home, value === '~' ? '' : value.replace(/^~[\\/]/, ''));
      if (!await fs.stat(filename).then(stat => stat.isDirectory(), () => false)) {
        warning = `Default directory is unavailable: ${filename}`;
        filename = home;
      }
    }
    return { path: path.resolve(cwd, filename || cwd), tab: flag(argv, '--tab'), theme: flag(argv, '--theme'), warning, universe: flag(argv, '--universe') };
  }

  async function configFor(target) {
    const previous = configCache.get(target);
    const locations = await configLocations(path.resolve(target), configOptions);
    async function stamp(values = {}) {
      const variants = three ? ['rc', 'rc.three'] : ['rc'];
      const scopes = ancestors(path.resolve(target));
      const tracked = locations.flatMap(({ directory }) => [directory, ...['etc/profile', ruleFile, ...variants].map(name => path.join(directory, name)),
        ...scopes.flatMap(scope => variants.map(name => settingsFile(directory, scope, name)))]);
      tracked.push(...[values.stylesheet, values.bg].filter(Boolean));
      return (await Promise.all(tracked.map(async filename => { try { const stat = await fs.stat(filename); return `${filename}:${stat.mtimeMs}:${stat.size}:${stat.mode}`; } catch { return filename; } }))).join('|');
    }
    const signature = await stamp(previous?.config.values);
    if (previous?.signature === signature) { previous.config.keys = await keys.load(previous.config); return previous.config; }
    const config = await resolveConfig(target, configOptions);
    config.keys = await keys.load(config);
    const rules = await Promise.all(config.prefixes.map(async prefix => {
      const filename = path.join(prefix, ruleFile);
      try { return await fs.readFile(filename, 'utf8'); }
      catch (error) {
        if (!['ENOENT', 'ENOTDIR'].includes(error.code)) config.warnings.push(`${filename}: ${error.message}`);
        return '';
      }
    }));
    Object.defineProperty(config, 'languageRules', { value: rules.join('\n') });
    if (config.values.stylesheet) {
      try {
        const filename = config.values.stylesheet.startsWith('file:') ? require('node:url').fileURLToPath(config.values.stylesheet) : config.values.stylesheet;
        config.css = await fs.readFile(filename, 'utf8');
      } catch (error) { config.warnings.push(ui("theme-", error.message)); }
    }
    if (config.values.bg) {
      try {
        const filename = config.values.bg.startsWith('file:') ? require('node:url').fileURLToPath(config.values.bg) : config.values.bg;
        const bytes = await fs.readFile(filename);
        const mime = (await files.detect(filename, bytes)).mime;
        if (mime.startsWith('image/') && bytes.length < 16 * 1024 * 1024) config.background = `data:${mime};base64,${bytes.toString('base64')}`;
      } catch (error) { config.warnings.push(ui("background-", error.message)); }
    }
    configCache.set(target, { signature: await stamp(config.values), config });
    return config;
  }

  async function appendEditorRecord(relative, line) {
    const filename = path.join(userDirectory(), relative);
    await fs.mkdir(path.dirname(filename), { recursive: true, mode: 0o700 });
    const handle = await fs.open(filename, 'a+', 0o600);
    try {
      const { size } = await handle.stat();
      const tail = Buffer.alloc(1);
      if (size) await handle.read(tail, 0, 1, size - 1);
      await handle.appendFile(size && tail[0] !== 10 ? '\n' + line : line, 'utf8');
    } finally { await handle.close(); }
  }

  function refreshApp(reloadPlugins = false) {
    configCache.clear();
    send('app-changed', { reloadPlugins });
    return { refreshing: true };
  }

  async function agentAction(focus, tabId, directory, action, args) {
    if (!args || typeof args !== 'object' || Array.isArray(args)) throw new Error('Provide an app action with a JSON object.');
    if (action === 'app.refresh') return refreshApp(true);
    if (action === 'app.open') {
      if (typeof args.path !== 'string' || !args.path) throw new Error('Provide a path.');
      const filename = path.resolve(directory, args.path);
      await fs.stat(filename);
      send('open', { path: filename, tab: focuses.get(tabId)?.worldRoot ? undefined : tabId });
      return { opening: filename };
    }
    if (action === 'settings.set') {
      const { values, scope = focus.cwd } = args;
      if (!values || typeof values !== 'object' || Array.isArray(values) || !Object.keys(values).length ||
          Object.values(values).some(value => !['string', 'number', 'boolean'].includes(typeof value)) ||
          typeof scope !== 'string' || !path.isAbsolute(scope)) throw new Error('Provide settings values and an absolute scope.');
      if (Object.hasOwn(values, 'plugins')) {
        const plugins = JSON.parse(values.plugins);
        if (!Array.isArray(plugins) || plugins.some(item => typeof item !== 'string')) throw new Error('Plugins must be a JSON array of paths.');
      }
      await saveSettings(values, scope, configOptions);
      refreshApp();
      return { saved: Object.keys(values), scope };
    }
    const config = await configFor(focus.cwd);
    if (action === 'settings.get') {
      const keys = args.keys;
      if (keys !== undefined && (!Array.isArray(keys) || keys.some(key => typeof key !== 'string'))) throw new Error('Provide an array of setting names.');
      return { directory: focus.cwd, configDirectory: config.userDirectory, files: config.files,
        ...(keys ? { values: Object.fromEntries(keys.map(key => [key, Object.hasOwn(config.values, key) ? config.values[key] : null])) } : { keys: Object.keys(config.values).sort() }) };
    }
    if (action === 'mail.status') return { selfAddressConfigured: Boolean(config.values.mail_self), transportConfigured: Boolean(config.values.mail_transport) };
    if (action === 'mail.send' || action === 'mail.draft') return mail(action.slice(5), args, { config, directory, openExternal: url => shell.openExternal(url) });
    throw new Error('Unknown app action.');
  }

  async function watchDirectory(focus) {
    focus.watcher?.close();
    clearTimeout(focus.watchTimer);
    try {
      focus.watcher = watch(await worlds.physical(focus), () => {
        clearTimeout(focus.watchTimer);
        focus.watchTimer = setTimeout(() => send('directory-changed', { id: focus.id }), 150);
      });
      focus.watcher.on('error', () => {});
    } catch {}
  }

  async function navigate(id, directory, fromShell = false) {
    const focus = focuses.get(id);
    if (!focus) throw new Error(ui("that-tab-has-closed-"));
    directory = worlds.directory(focus, directory);
    const stat = await fs.stat(await worlds.physical(focus, directory));
    if (!stat.isDirectory()) throw new Error(ui("choose-a-directory-"));
    focus.cwd = directory;
    publishTabs();
    await watchDirectory(focus);
    if (!fromShell && focus.terminalId && !focus.guest?.native) {
      const cwd = focus.guest ? '/' + path.relative(focus.guest.cwd, directory) : await worlds.physical(focus, directory);
      host.send({ type: 'cd', id: focus.terminalId, cwd });
    }
    const config = await configFor(focus.guest ? userDirectory() : directory);
    return { worldRoot: focus.worldRoot || null, worldName: focus.worldName || null,
      samuel: samuel || Boolean(focus.guest), guestMode: focus.guest ? (focus.guest.native ? 'native' : 'bubblewrap') : null,
      systemRoot: focus.guest?.cwd || path.parse(directory).root, cwd: directory, entries: await worlds.list({ ...focus, cwd: directory }, config.values.show_hidden === 'true'), config };
  }

  async function accessAnchor(id, directory) {
    const focus = focuses.get(id);
    if (!focus?.anchor) throw new Error('That tab has closed.');
    if (directory === undefined) return tabAnchor.read(focus.anchor.filename);
    if (typeof directory !== 'string' || !path.isAbsolute(directory)) throw new Error('Choose an existing directory for @.');
    const anchor = path.resolve(directory);
    if (focus.guest && worlds.directory(focus, anchor) !== anchor) throw new Error('Choose a directory inside the current /.');
    const target = worlds.directory(focus, anchor) === anchor ? await worlds.physical(focus, anchor) : anchor;
    if (!(await fs.stat(target).catch(() => null))?.isDirectory()) throw new Error(`Choose an existing directory for @. ${anchor}`);
    if (focuses.get(id) !== focus) throw new Error('That tab has closed.');
    if (await tabAnchor.read(focus.anchor.filename) !== anchor) await tabAnchor.write(focus.anchor.filename, anchor);
    return anchor;
  }

  async function sourcePath(filename) {
    const focus = [...focuses.values()].find(item => {
      const root = item.guest?.cwd || (item.worldName !== 'folder' && item.worldRoot);
      return root && (filename === root || filename.startsWith(root + path.sep));
    });
    return focus ? worlds.physical(focus, filename) : filename;
  }

  async function destination(filename) {
    const focus = [...focuses.values()].find(item => {
      const root = item.guest?.cwd || (item.worldName !== 'folder' && item.worldRoot);
      return root && filename.startsWith(root + path.sep);
    });
    if (!focus) return filename;
    return path.join(await worlds.physical(focus, path.dirname(filename)), path.basename(filename));
  }

  async function startTerminal(focus, id) {
    if (typeof id !== 'string' || terminals.has(id)) throw new Error('Invalid terminal.');
    const config = await configFor(focus.guest ? userDirectory() : focus.cwd);
    const cwd = await worlds.physical(focus);
    if (focuses.get(focus.id) !== focus) throw new Error('Closed tab.');
    if (terminals.has(id)) throw new Error('Invalid terminal.');
    if ([...terminals.values()].includes(focus.id)) throw new Error('This app tab already has a shell.');
    terminals.set(id, focus.id); focus.terminalId = id;
    if (focus.guest) {
      host.send({ type: 'start', id, cwd: focus.guest.cwd, guest: focus.guest });
      if (focus.guest.native) return;
      const anchor = await tabAnchor.read(focus.anchor.filename);
      if (anchor !== focus.guest.cwd) host.send({ type: 'anchor', id, directory: '/' + path.relative(focus.guest.cwd, anchor) });
      if (focus.cwd !== focus.guest.cwd) host.send({ type: 'cd', id, cwd: '/' + path.relative(focus.guest.cwd, focus.cwd) });
      return;
    }
    host.send({ type: 'start', id, cwd, env: { ...config.environment, YHWH_USER_PREFIX: userPrefix(), YHWH_TAB: focus.id, YHWH_WINDOW: windowSession?.id, YHWH_TAB_ANCHOR: focus.anchor.filename, YHWH_CWAT: await tabAnchor.read(focus.anchor.filename), YHWH_ROOT: path.parse(cwd).root, YHWH_INTERFACE: interfaceName, YHWH_THREE_DATA_DIR: three ? profile : '', PATH: [path.join(paths.root, 'bin'), config.environment.PATH || process.env.PATH].join(path.delimiter) } });
  }

  async function shellState(focus) {
    return !focus?.guest && focus?.terminalId ? tabAnchor.readShell(focus.anchor.filename) : [];
  }

  function liveSearchPath(runtime, fallback) {
    if (runtime.length < 7) return fallback;
    return runtime[2].split(path.delimiter).map(directory => path.resolve(runtime[0], directory)).join(path.delimiter);
  }

  async function shellPrefix(focus, action) {
    if (!focus) throw new Error('Closed tab.');
    const guestRoot = focus.guest?.cwd;
    if (action === 'installation' || action === 'install-log') {
      if (guestRoot || process.platform === 'win32') throw new Error('Manage the installation prefix from a Unix host tab.');
      const layout = await installPaths();
      if (action === 'installation') return layout;
      if (!layout.logExists) throw new Error('The app log has not been created yet.');
      return layout.log;
    }
    const user = guestRoot ? path.join(guestRoot, 'etc/yhwh') : userPrefix();
    const config = await configFor(guestRoot ? userDirectory() : focus.cwd);
    const runtime = await shellState(focus);
    const live = runtime.length >= 7;
    const guestLocation = filename => path.join(guestRoot, path.posix.resolve('/', filename));
    const records = runtime.slice(7);
    const livePrefix = records.find(record => record.startsWith('__yhwh_prefix='))?.slice('__yhwh_prefix='.length);
    const installation = guestRoot ? null : await installPaths(livePrefix
      ? { ...process.env, PREFIX: /^~(?:\/|$)/.test(livePrefix) ? livePrefix : path.resolve(runtime[0], livePrefix) } : process.env);
    const dirs = installation?.dirs || Object.fromEntries(['bin', 'lib', 'etc'].map((name, index) =>
      [name, guestLocation(focus.guestLayout?.[index + 1] || '/usr/local/' + name)]));
    const profileFile = path.join(user, guestRoot ? 'profile' : 'etc/profile');
    const pathValue = live ? runtime[2] : guestRoot ? focus.guestLayout?.[0] ?? '/usr/local/bin:/usr/bin:/bin'
      : [config.environment.PATH, dirs.bin].filter(Boolean).join(path.delimiter);
    const shellNames = kind => records.filter(record => record.startsWith(kind + '='))
      .map(record => record.slice(kind.length + 1)).filter(name => name && !/^__?yhwh_/.test(name));
    if (action === 'layout') return { prefix: installation?.prefix, dirs, profile: profileFile, path: pathValue, guest: Boolean(guestRoot) };
    if (action === 'logos') {
      if (!installation) return { message: 'Open a host tab to browse the host shell and its installation prefix.' };
      return { bin: dirs.bin, aliases: shellNames('alias'), functions: shellNames('function'), scripts: await executableNames(dirs.bin) };
    }
    if (action === 'bshrc-status' || action === 'bshrc-install') {
      if (guestRoot) throw new Error('Manage ~/.bshrc from a host tab.');
      if (action === 'bshrc-install') {
        await initPrefix(user);
        await installBshrc({ prefix: user });
      }
      return bshrcStatus();
    }
    if (action === 'install-path') {
      if (guestRoot) throw new Error('Run yhwh rc from a host shell.');
      return installPath();
    }
    const ensure = directory => guestRoot
      ? universes.guestPath(guestRoot, path.relative(guestRoot, directory), true)
      : fs.mkdir(directory, { recursive: true }).then(() => directory);
    if (action === 'commands') {
      const names = new Set(['alias', 'function', 'builtin'].flatMap(shellNames));
      const from = async (folder, resolve) => {
        for (const name of await executableNames(folder, resolve).catch(() => [])) names.add(name);
      };
      const folders = pathValue === '' && !live ? [] : [...new Set(pathValue.split(path.delimiter))];
      await Promise.all(folders.map(async folder => {
        const location = path.resolve(live ? runtime[0] : focus.cwd, folder);
        if (guestRoot) {
          const directory = path.posix.resolve('/' + path.relative(guestRoot, focus.cwd), folder);
          const resolve = part => universes.guestPath(guestRoot, path.posix.join(directory, path.basename(part)));
          const resolved = await universes.guestPath(guestRoot, directory).catch(() => null);
          if (resolved) await from(resolved, resolve);
        } else await from(location);
      }));
      return [...names].sort((a, b) => a.localeCompare(b)).slice(0, 6000);
    }
    if (['bin', 'lib', 'etc'].includes(action)) {
      const directory = dirs[action];
      await ensure(directory);
      return directory;
    }
    if (action === 'profile') {
      const source = await fs.readFile(paths.etc('profile'), 'utf8');
      const parent = await ensure(path.dirname(profileFile));
      await fs.writeFile(path.join(parent, path.basename(profileFile)), source, { mode: 0o600, flag: 'wx' }).catch(error => { if (error.code !== 'EEXIST') throw error; });
      return profileFile;
    }
    if (action === 'home-rc') {
      const filename = guestRoot ? path.join(guestRoot, 'root/.shrc') : path.join(os.homedir(), '.bshrc');
      const parent = await ensure(path.dirname(filename));
      const target = path.join(parent, path.basename(filename));
      const preserve = error => { if (error.code !== 'EEXIST') throw error; };
      if (guestRoot) {
        await fs.writeFile(target, '', { mode: 0o600, flag: 'wx' }).catch(preserve);
        return filename;
      }
      if (await fs.lstat(target).catch(error => { if (error.code !== 'ENOENT') throw error; })) return filename;
      const source = await fs.readFile(paths.etc('shell', 'bshrc'));
      const staging = await fs.mkdtemp(path.join(parent, '.bshrc-'));
      try {
        const draft = path.join(staging, 'bshrc');
        await fs.writeFile(draft, source, { mode: 0o600 });
        await fs.link(draft, target).catch(preserve);
      } finally {
        await fs.rm(staging, { recursive: true, force: true });
      }
      return filename;
    }
    throw new Error('Unknown shell action.');
  }

  async function start(argv, cwd) {
    samuel = await isSamuelRuntime();
    await fs.mkdir(profile, { recursive: true });
    await Promise.all(['bin', 'lib', 'etc'].map(name => fs.mkdir(path.join(userDirectory(), name), { recursive: true })));
    if (process.platform !== 'win32') await initPrefix(userPrefix()).catch(error => process.stderr.write(`yhwh: ${error.message}\n`));
    const terminalAppearance = await ghosttyAppearance();
    if (terminalAppearance?.fontSize) configOptions.terminalFontSize = String(terminalAppearance.fontSize);
    const configured = await defaultDirectory();
    const initial = await request(argv, cwd, configured);
    const initialConfig = await resolveConfig(initial.path, configOptions);
    await keys.seed(userDirectory(), initialConfig.values.keys_directory);
    host = spawn(process.env.YHWH_NODE || 'node', [path.join(paths.root, 'src/tools/default/terminal-host.cjs')], {
      env: { ...process.env, ELECTRON_RUN_AS_NODE: undefined }, stdio: ['ignore', 'pipe', 'pipe', 'ipc'], windowsHide: true,
    });
    host.stderr.on('data', data => process.stderr.write(data));
    host.stdout.on('data', () => {});
    host.on('error', error => send('terminal', { type: 'error', message: error.message }));
    host.on('exit', code => { if (!quitting) send('terminal', { type: 'error', message: ui("terminal-process-exited-restart-the-app-to-start", code) }); });
    host.on('message', async message => {
      send('terminal', message);
      const focus = focuses.get(terminals.get(message.id));
      if (message.type === 'exit') { terminals.delete(message.id); if (focus?.terminalId === message.id) focus.terminalId = null; }
      if (message.type === 'cwd' && focus?.terminalId === message.id) {
        const directory = focus.guest ? path.join(focus.guest.cwd, message.cwd) : message.cwd;
        if (focus.worldName === 'folder' && worlds.directory(focus, directory) !== directory) return;
        try { send('navigation', { id: focus.id, ...await navigate(focus.id, directory, true) }); }
        catch (error) { if (!focus.guest || error.code !== 'ENOENT') send('error', error.message); }
      }
      if (message.type === 'anchor' && focus?.guest && focus.terminalId === message.id && path.isAbsolute(message.directory)) {
        try { await accessAnchor(focus.id, path.join(focus.guest.cwd, message.directory)); }
        catch {}
      }
      if (message.type === 'layout' && focus?.guest && focus.terminalId === message.id && message.values.length === 5) {
        focus.guestLayout = message.values;
      }
    });
    try { windowSession = openWindow(); }
    catch (error) { process.stderr.write(`yhwh: ${error.message}\n`); }
    handle('bootstrap', async () => {
      loaded = true;
      return { root, interface: interfaceName, samuel, effectsURL: three ? pathToFileURL(require('../../lib/paths.cjs').output('three/renderer.js')).href : null, initial, defaultDirectory: configured, pending: pendingOpens.splice(0), words: JSON.parse(await fs.readFile(require('../../lib/paths.cjs').etc('default', 'words.json'), 'utf8')), home: os.homedir(), platform: process.platform, terminalAppearance };
    });
    handle('exodus:first-root', () => firstRoot(userDirectory(), url => shell.openExternal(url)));
    handle('shell:covenant', () => require('../../lib/cvnt.cjs').open());
    async function newFocus(id, directory, state = {}) {
      if (typeof id !== 'string' || focuses.has(id)) throw new Error(ui("invalid-tab-"));
      const focus = { id, cwd: path.resolve(directory), ...state };
      focuses.set(id, focus);
      try {
        const result = await navigate(id, focus.cwd, true);
        focus.anchor = await tabAnchor.create(result.cwd, anchor => {
          if (focus.terminalId && !focus.guest?.native) host.send({ type: 'anchor', id: focus.terminalId,
            directory: focus.guest ? '/' + path.relative(focus.guest.cwd, anchor) : undefined });
          send('anchor-changed', { id, anchor });
        });
        await startTerminal(focus, id);
        publishTabs();
        return { ...result, anchor: result.cwd };
      } catch (error) { focus.anchor?.close(); focus.watcher?.close(); clearTimeout(focus.watchTimer); focuses.delete(id); publishTabs(); throw error; }
    }
    handle('focus:new', (id, directory) => newFocus(id, directory));
    handle('focus:order', (order, active) => {
      tabOrder = order.filter(id => focuses.has(id));
      activeTab = focuses.has(active) ? active : undefined;
      publishTabs();
    });
    handle('@-get', id => accessAnchor(id));
    handle('@-set', (id, directory) => accessAnchor(id, directory ?? focuses.get(id)?.cwd));
    handle('folder-menu:list', folderMenu.list);
    handle('folder-menu:run', async (id, name, directory) => {
      const focus = focuses.get(id);
      if (!focus) throw new Error('That tab has closed.');
      if (worlds.directory(focus, directory) !== path.resolve(directory)) throw new Error('That folder is outside the current view.');
      const cwd = await worlds.physical(focus, path.resolve(directory));
      const { environment } = await configFor(focus.cwd);
      return folderMenu.run(name, cwd, { ...environment, YHWH_TAB: id, YHWH_TAB_ANCHOR: focus.anchor.filename, PATH: [path.join(paths.root, 'bin'), environment.PATH || process.env.PATH].join(path.delimiter) });
    });
    handle('universe:go', async (id, from, directory, options) => {
      const focus = focuses.get(from);
      if (!focus) throw new Error('Closed tab.');
      directory = worlds.directory(focus, directory);
      const physical = await worlds.physical(focus, directory);
      if (options.mode === 'folder') {
        const root = await universes.openRoot(physical, options.raw === true);
        const previousDirectory = await worlds.physical(focus);
        if (focuses.get(from) !== focus) throw new Error('Closed tab.');
        return newFocus(id, root, { worldRoot: root, worldName: 'folder', previousDirectory });
      }
      const guest = await universes.go(physical, {
        mounts: options.mounts, writableMounts: options.writableMounts,
        mountBase: await worlds.physical(focus),
        network: options.network === true, sudo: options.sudo === true,
        raw: options.raw === true, native: options.mode === 'native', startup: paths.etc('shell', 'guest'), term: 'xterm-256color',
      });
      if (focuses.get(from) !== focus) throw new Error('Closed tab.');
      return newFocus(id, guest.cwd, { guest });
    });
    handle('universe:cd', async (id, directory) => {
      const focus = focuses.get(id);
      if (!focus) throw new Error('Closed tab.');
      directory = worlds.directory(focus, directory);
      await universes.enter(await worlds.physical(focus, directory));
      return directory;
    });
    handle('universe:create', async (id, name, template, image) => {
      const focus = focuses.get(id);
      if (!focus) throw new Error('Closed tab.');
      if (focus.creatingUniverse) throw new Error('This tab is already creating a universe.');
      const controller = new AbortController();
      focus.creatingUniverse = controller;
      const directory = focus.cwd;
      try {
        universeName(name);
        const cwd = await worlds.physical(focus, directory);
        const options = { signal: controller.signal };
        if (template === 'plain') {
          const config = await configFor(focus.guest ? userDirectory() : directory);
          const runtime = !focus.guest && focus.terminalId
            ? (await fs.readFile(path.join(path.dirname(focus.anchor.filename), 'shell'), 'utf8').catch(() => '')).split('\0')
            : [];
          options.cwd = cwd;
          options.env = { ...config.environment };
          if (runtime[0] === cwd && runtime[2] !== undefined) {
            options.env.PATH = runtime[2];
            const origin = runtime[6]?.match(/^__yhwh_lord_source=(.*)$/s)?.[1];
            if (origin) options.env.YHWH_LORD_IS = origin;
            else if (origin === '') delete options.env.YHWH_LORD_IS;
          }
          options.configure = () => config.values.lord_source;
        }
        await universes.create(path.join(cwd, name), template, image, options);
        return path.join(directory, name);
      } finally { focus.creatingUniverse = null; }
    });
    handle('universe:cancel', id => {
      focuses.get(id)?.creatingUniverse?.abort();
    });
    handle('focus:close', id => {
      const focus = focuses.get(id); focus?.watcher?.close(); clearTimeout(focus?.watchTimer); focuses.delete(id);
      focus?.anchor?.close();
      publishTabs();
      focus?.creatingUniverse?.abort();
      for (const [terminalId, owner] of terminals) if (owner === id) { terminals.delete(terminalId); host.send({ type: 'close', id: terminalId }); }
    });
    handle('terminal:open', async (id, terminalId) => {
      const focus = focuses.get(id); if (!focus) throw new Error('Closed tab.');
      await startTerminal(focus, terminalId);
    });
    handle('terminal:close', (id, terminalId) => {
      if (terminals.get(terminalId) !== id) return;
      terminals.delete(terminalId); host.send({ type: 'close', id: terminalId });
      if (focuses.get(id)?.terminalId === terminalId) focuses.get(id).terminalId = null;
    });
    handle('shell:prefix', (id, action) => shellPrefix(focuses.get(id), action));
    handle('terminal:run', async (id, source) => {
      const focus = focuses.get(id);
      if (!focus?.terminalId) throw new Error('Open this tab’s shell first.');
      if (focus.guest?.native) throw new Error('Enter commands directly in the chroot terminal.');
      if (typeof source !== 'string' || !source.trim() || source.includes('\0') || Buffer.byteLength(source) > 16000) throw new Error('Enter a shell command up to 16 KB.');
      host.send({ type: 'run', id: focus.terminalId, source });
    });
    handle('world:enter', async (id, name) => {
      const focus = focuses.get(id);
      if (!focus) throw new Error('Closed tab.');
      const folder = path.isAbsolute(name);
      if (focus.guest && !folder) throw new Error('Open this world in a new tab.');
      const target = folder ? worlds.directory(focus, name) : null;
      const physical = folder ? await universes.openRoot(await worlds.physical(focus, target), true) : await worlds.enter(name);
      const directory = focus.guest ? target : physical;
      const previous = { worldRoot: focus.worldRoot, worldName: focus.worldName, previousDirectory: focus.previousDirectory };
      focus.previousDirectory ??= focus.cwd;
      focus.worldRoot = directory;
      focus.worldName = folder ? 'folder' : name;
      try { return await navigate(id, directory); }
      catch (error) { Object.assign(focus, previous); throw error; }
    });
    handle('world:leave', async id => {
      const focus = focuses.get(id);
      if (!focus) throw new Error('Closed tab.');
      if (focus.guest && focus.worldName !== 'folder') return navigate(id, focus.guest.cwd);
      let directory = focus.worldName === 'folder' ? focus.previousDirectory : null;
      focus.worldRoot = focus.worldName = focus.previousDirectory = null;
      if (directory && !await worlds.physical(focus, directory).then(path => fs.stat(path)).then(stat => stat.isDirectory(), () => false)) directory = null;
      return navigate(id, directory || focus.guest?.cwd || os.homedir());
    });
    handle('world:books', name => worlds.books(name));
    handle('world:quotes', () => fs.readFile(require('../../lib/paths.cjs').etc('default', 'fan-mail.json'), 'utf8').then(JSON.parse));
    handle('verse:catalog', () => verses.catalog());
    handle('verse:chapter', (book, chapter) => verses.chapter(book, chapter));
    handle('verse:get', reference => verses.get(reference));
    handle('verse:random', () => verses.random('Genesis'));
    handle('verse:commentary', (id, text) => verses.saveCommentary(id, text));
    handle('navigate', navigate);
    handle('list', async id => { const focus = focuses.get(id); if (!focus) throw new Error(ui("closed-tab-")); const config = await configFor(focus.guest ? userDirectory() : focus.cwd); return { cwd: focus.cwd, samuel: samuel || Boolean(focus.guest), entries: await worlds.list(focus, config.values.show_hidden === 'true'), config }; });
    handle('directory:list', async (id, directory) => {
      const focus = focuses.get(id); if (!focus) throw new Error('Closed tab.');
      const cwd = worlds.directory(focus, directory);
      const config = await configFor(focus.guest ? userDirectory() : cwd);
      return worlds.list({ ...focus, cwd }, config.values.show_hidden === 'true');
    });
    handle('chat', async (tabId, thread, messages, attachments, selectedEnergy) => {
      const tabFocus = focuses.get(tabId);
      if (!tabFocus) throw new Error('Closed tab.');
      if (!thread || !/^[a-f\d-]{36}$/.test(thread.id) || typeof thread.directory !== 'string' || !path.isAbsolute(thread.directory)) throw new Error('Invalid conversation directory.');
      if (tabFocus.guest) {
        const directory = path.resolve(thread.directory);
        if (worlds.directory(tabFocus, directory) !== directory) throw new Error('Start a conversation inside this guest.');
        const guestDirectory = '/' + path.relative(tabFocus.guest.cwd, await worlds.physical(tabFocus, directory));
        return { answer: guestChat(guestDirectory, messages, attachments) };
      }
      if (thread.guestRoot) throw new Error('Open this conversation in its guest tab.');
      if (conversations.has(thread.id)) throw new Error('Already waiting for a reply.');
      const controller = new AbortController();
      conversations.set(thread.id, controller);
      try {
        // A resumed conversation keeps its original directory, regardless of
        // which file or tab is currently open.
        const focus = { cwd: path.resolve(thread.directory) };
        if (thread.worldRoot) Object.assign(focus, await worlds.conversation(thread.worldRoot, focus.cwd));
        const physical = await worlds.physical(focus);
        if (!await fs.stat(physical).then(stat => stat.isDirectory(), () => false)) throw new Error('This conversation’s directory is unavailable. Start a new chat to work in another directory.');
        const directory = await fs.realpath(physical);
        const config = await configFor(focus.cwd);
        const energy = Number.isInteger(selectedEnergy) && selectedEnergy >= 0 && selectedEnergy <= levelAt(Infinity).energy
          ? selectedEnergy : freeEnergy(config.values);
        const runtime = await shellState(tabFocus);
        const commandPrefix = process.platform !== 'win32' ? await fs.realpath(userPrefix()).catch(() => undefined) : undefined;
        const environment = { ...config.environment, YHWH_TAB: tabId, YHWH_TAB_ANCHOR: tabFocus.anchor.filename, YHWH_INTERFACE: interfaceName, YHWH_USER_PREFIX: commandPrefix,
          PATH: [path.join(paths.root, 'bin'), liveSearchPath(runtime, config.environment.PATH || process.env.PATH),
            commandPrefix && path.join(commandPrefix, 'bin')].filter(Boolean).join(path.delimiter) };
        const app = { configDirectory: await fs.realpath(userDirectory()), commandPrefix, environment,
          dispatch: (action, args) => agentAction(focus, tabId, directory, action, args) };
        const answer = await chat({ directory, energy, samuel, messages, attachments, app }, { signal: controller.signal });
        const prompt = messages.at(-1).content;
        if (samuel || !prompt.trim() || process.platform === 'win32') return { answer };
        try {
          const current = await shellState(focuses.get(tabId));
          const command = await publish(prompt, { cwd: directory, names: current.slice(6),
            env: { ...process.env, PATH: liveSearchPath(current, environment.PATH) } });
          return { answer, command };
        } catch (error) { return { answer, commandError: error.message }; }
      } finally { conversations.delete(thread.id); refreshApp(); }
    });
    handle('file:read', async filename => {
      const logical = path.resolve(filename);
      // The target supplies relative links and language detection; the tab keeps the path the user opened.
      const target = await fs.realpath(await sourcePath(logical));
      const config = await configFor(target);
      const file = await files.read(target, config.values, config.languageRules);
      if (file.kind === 'image' || file.kind === 'video') file.url = await mediaURL(target, file.mime);
      return { ...file, path: logical, name: path.basename(logical), linkPath: target === logical ? undefined : target, config };
    });
    handle('editor:language-rule', (filename, language, scope) => appendEditorRecord(ruleFile, languageRuleLine(path.resolve(filename), language, scope)));
    handle('editor:language-feedback', feedback => appendEditorRecord(feedbackFile, languageFeedbackLine(feedback)));
    handle('path:stat', async filename => { const absolute = path.resolve(filename); const stat = await fs.stat(await sourcePath(absolute)); return { path: absolute, directory: stat.isDirectory() }; });
    handle('file:save', async (filename, ...args) => files.save(await destination(filename), ...args));
    handle('file:create', async (filename, directory) => files.create(await destination(filename), directory));
    handle('file:move', async (source, target) => files.move(await sourcePath(source), await destination(target)));
    handle('file:copy', async (source, target) => { target = await destination(target); await fs.cp(await sourcePath(source), target, { recursive: true, errorOnExist: true, force: false }); return target; });
    handle('file:trash', filename => sourcePath(filename).then(value => require('../../lib/trash.cjs').trash(value, target => shell.trashItem(target))));
    handle('file:external', async filename => {
      const error = await shell.openPath(await sourcePath(filename));
      if (error) throw new Error(error);
    });
    handle('file:reveal', filename => sourcePath(filename).then(value => shell.showItemInFolder(value)));
    handle('clipboard:path', (filename, relativeTo) => clipboard.writeText(relativeTo ? path.relative(relativeTo, filename) || '.' : path.resolve(filename)));
    handle('clipboard:text', text => clipboard.writeText(text));
    handle('choose', platform.choose);
    handle('choose:save', platform.chooseSave);
    handle('settings:save', async (values, scope) => { await saveSettings(values, scope, configOptions); configCache.clear(); });
    handle('config:reload', () => configCache.clear());
    handle('words:read', async () => JSON.parse(await fs.readFile(paths.etc('default', 'words.json'), 'utf8')));
    handle('mail', async (id, action, fields) => {
      const focus = focuses.get(id); if (!focus) throw new Error('Closed tab.');
      return mail(action, fields, { config: await configFor(focus.cwd), directory: await worlds.physical(focus), openExternal: url => shell.openExternal(url) });
    });
    handle('keys:save', async (id, value, action, command, expected, when) => {
      const focus = focuses.get(id); if (!focus) throw new Error('Closed tab.');
      if (focus.guest) throw new Error('Edit the host keyboard bindings from a host tab.');
      await keys.saveHome(await configFor(focus.cwd), value, action, command, expected, when);
      configCache.clear();
    });
    handle('keys:run', async (id, combo, context = '', help = false) => {
      const focus = focuses.get(id); if (!focus) throw new Error('Closed tab.');
      const config = await configFor(focus.cwd);
      const binding = config.keys.bindings.find(item => item.combo === combo);
      if (!binding) throw new Error('Key binding no longer exists. Reload keys.');
      if (binding.kind !== 'exec') return binding;
      return keys.program(binding.filename, help === true ? ['--help'] : [], { cwd: await worlds.physical(focus), env: { ...config.environment, PATH: [path.join(paths.root, 'bin'), config.environment.PATH || process.env.PATH].join(path.delimiter), YHWH_KEY: combo, YHWH_PREFIX: binding.prefix, YHWH_TAB: id, YHWH_TAB_ANCHOR: focus.anchor.filename }, input: String(context) });
    });
    handle('keys:shell', async (id, command, directory = '') => {
      const focus = focuses.get(id); if (!focus) throw new Error('Closed tab.');
      const config = await configFor(focus.cwd);
      const view = keys.namespace(config.keys.bindings, `cd ${directory}`);
      if (/^cd(?:\s|$)/.test(command.trim())) { const next = keys.namespace(config.keys.bindings, command, directory); return { directory: next.directory, stdout: keys.listing(next.bindings), code: 0 }; }
      if (['ls', 'pwd'].includes(command.trim())) return { directory, stdout: command.trim() === 'pwd' ? `/${directory}\n` : keys.listing(view.bindings), code: 0 };
      return keys.program(process.env.YHWH_BASH || 'bash', ['--noprofile', '--norc', '-c', command], { cwd: await worlds.physical(focus), env: { ...config.environment, YHWH_KEYS_NAMESPACE: directory, YHWH_PREFIX: config.userDirectory }, input: keys.listing(view.bindings) });
    });
    handle('config:open', async () => {
      const filename = settingsFile(userDirectory(), path.parse(os.homedir()).root, three ? 'rc.three' : 'rc');
      await fs.mkdir(path.dirname(filename), { recursive: true });
      await fs.writeFile(filename, '', { mode: 0o600, flag: 'wx' }).catch(error => { if (error.code !== 'EEXIST') throw error; });
      return filename;
    });
    handle('words:save', async words => {
      const filename = require('../../lib/paths.cjs').etc('default', 'words.json');
      const original = JSON.parse(await fs.readFile(filename, 'utf8'));
      for (const [key, value] of Object.entries(words)) { if (!(key in original) || typeof value !== 'string') throw new Error(ui("unknown-text-entry-")); original[key] = value; }
      await fs.writeFile(filename, `${JSON.stringify(original, null, 2)}\n`);
      return original;
    });
    handle('plugins', async (configuration, origins = {}) => {
      const directories = [path.join(root, 'plugins', 'hello-world')];
      let extra = [];
      try { extra = JSON.parse(configuration || '[]'); } catch { throw new Error(ui("plugins-must-be-a-json-array-of-plugin-directori")); }
      for (const value of extra) directories.push(path.resolve(origins.plugins || userDirectory(), value));
      const plugins = [];
      for (const directory of [...new Set(directories)]) {
        try { plugins.push({ directory, source: await fs.readFile(path.join(directory, 'main.js'), 'utf8') }); }
        catch (error) { plugins.push({ directory, error: error.message }); }
      }
      return plugins;
    });
    handle('circus', () => require('../../lib/circus.cjs').nextPair());
    handle('external', async url => {
      const parsed = new URL(url);
      if (!['https:', 'http:', 'mailto:'].includes(parsed.protocol)) throw new Error(ui("only-web-and-email-links-can-open-externally-"));
      await shell.openExternal(parsed.href);
    });
    handle('offering:piece', async directory => {
      const filename = await platform.choose('file', directory, ui("choose-a-piece-offering"));
      if (!filename) return null;
      // A mailto cannot attach files portably. State that explicitly; never claim
      // that choosing a file uploaded or emailed its contents.
      const body = ui("i-d-like-to-share-as-a-piece-offering-attach-the", path.basename(filename));
      await shell.openExternal(`mailto:yhwh@thedynamiclinker.com?subject=${encodeURIComponent(ui("piece-offering"))}&body=${encodeURIComponent(body)}`);
      return filename;
    });
    handle('window:close', () => { quitting = true; platform.close(); });
  }

  function open(opening) {
    if (loaded) send('open', opening);
    else pendingOpens.push(opening);
  }

  function terminal(type, message) {
    if (['write', 'resize'].includes(type) && terminals.has(message?.id)) host.send({ ...message, type });
  }

  function quit() {
    if (quitting || !loaded) return true;
    send('command', 'quit');
    return false;
  }

  function stop() {
    quitting = true;
    windowSession?.close();
    windowSession = undefined;
    for (const controller of conversations.values()) controller.abort();
    for (const focus of focuses.values()) {
      focus.anchor?.close();
      focus.watcher?.close(); clearTimeout(focus.watchTimer);
      focus.creatingUniverse?.abort();
    }
    if (host?.connected) host.disconnect();
  }

  return { start, open, request, terminal, quit, stop };
};
