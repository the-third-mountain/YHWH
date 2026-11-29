const fs = require('node:fs/promises');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { executable } = require('../../lib/executable.cjs');

const probe = `
imports.gi.versions.Gtk = '3.0';
imports.gi.versions.WebKit2 = '4.1';
imports.gi.versions.Soup = '3.0';
const { Gtk, WebKit2, Soup } = imports.gi;
if (!Gtk.Application || !Soup.MessageHeaders || !WebKit2.UserContentManager.prototype.register_script_message_handler_with_reply)
  throw new Error('WebKitGTK 2.40 or newer is required.');
print('CJS ' + imports.system.version + ', GTK ' + Gtk.get_major_version() + '.' + Gtk.get_minor_version() +
  ', WebKitGTK ' + WebKit2.get_major_version() + '.' + WebKit2.get_minor_version() + '.' + WebKit2.get_micro_version());
`;

async function runtime() {
  if (process.platform !== 'linux') throw new Error('Sinammon requires Linux, Cinnamon CJS, GTK 3 and WebKitGTK 4.1.');
  const env = { ...process.env };
  const dataDirs = (env.XDG_DATA_DIRS || '').split(path.delimiter);
  const cinnamon = dataDirs.map(dir => /^(.+\/[^/]+-cjs-[^/]+)\/share(?:\/|$)/.exec(dir)?.[1]).filter(Boolean);
  let cjs = env.SINAMMON_CJS || await executable('cjs').catch(() => null);
  if (!cjs && cinnamon.length) cjs = await executable('cjs', cinnamon.map(dir => path.join(dir, 'bin'))).catch(() => null);
  let result = cjs && spawnSync(cjs, ['-c', probe], { env, encoding: 'utf8' });
  if (result?.status !== 0 && await fs.access('/etc/NIXOS').then(() => true, () => false)) {
    // Cinnamon and WebKit can be installed in the Nix store without their
    // outputs being on PATH or in the session's GI search path.
    const store = (await fs.readdir('/nix/store')).filter(name => !name.endsWith('.drv')).sort((a, b) =>
      b.slice(b.indexOf('-')).localeCompare(a.slice(a.indexOf('-')), 'en', { numeric: true }));
    const outputs = pattern => store.filter(name => pattern.test(name)).map(name => '/nix/store/' + name);
    const search = async (bases, subdir, filename) => {
      for (const base of bases) {
        const directory = path.join(base, subdir);
        if (await fs.access(path.join(directory, filename)).then(() => true, () => false)) return directory;
      }
      return null;
    };
    cjs ||= await executable('cjs', outputs(/-cjs-[\d.]+$/).map(dir => path.join(dir, 'bin'))).catch(() => null);
    const gtk = await search(outputs(/-gtk\+3-[\d.]+$/), 'lib/girepository-1.0', 'Gtk-3.0.typelib');
    const webkit = await search(outputs(/-webkitgtk-[\d.]+\+abi=4\.1$/), 'lib/girepository-1.0', 'WebKit2-4.1.typelib');
    const soup = await search(outputs(/-libsoup-3\.[\d.]+$/), 'lib/girepository-1.0', 'Soup-3.0.typelib');
    env.GI_TYPELIB_PATH = [env.GI_TYPELIB_PATH, webkit, gtk, soup].filter(Boolean).join(path.delimiter);
    if (!env.GST_PLUGIN_SYSTEM_PATH_1_0) {
      const gst = await Promise.all(['base', 'good', 'bad', 'ugly', 'libav'].map(name => {
        const packageName = name === 'libav' ? 'gst-libav' : 'gst-plugins-' + name;
        const candidates = outputs(new RegExp(`-${packageName}-[\\d.]+$`));
        return search(candidates, 'lib/gstreamer-1.0', 'libgst' + ({ base: 'playback', good: 'isomp4', bad: 'videoparsersbad', ugly: 'x264', libav: 'libav' })[name] + '.so');
      }));
      env.GST_PLUGIN_PATH_1_0 = [env.GST_PLUGIN_PATH_1_0, ...gst].filter(Boolean).join(path.delimiter);
    }
    result = cjs && spawnSync(cjs, ['-c', probe], { env, encoding: 'utf8' });
  }
  if (result?.status !== 0) {
    const details = result?.error?.message || result?.stderr?.trim();
    throw new Error('Install Cinnamon CJS, GTK 3 and WebKitGTK 4.1 (2.40+). Set SINAMMON_CJS or GI_TYPELIB_PATH for a custom installation.' + (details ? '\n' + details : ''));
  }
  return { cjs, env, version: result.stdout.trim() };
}

module.exports = { runtime };
