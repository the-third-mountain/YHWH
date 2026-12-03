const fs = require('node:fs/promises');
const { execFile } = require('node:child_process');
const { promisify } = require('node:util');
const { executable, systemDirs } = require('./executable.cjs');

const exec = promisify(execFile);
const linuxMarkers = ['/.dockerenv', '/.flatpak-info', '/run/.containerenv', '/run/systemd/container'];

async function isSamuelRuntime() {
  if (process.env.YHWH_SANDBOX === '1' || process.env.APP_SANDBOX_CONTAINER_ID) return true;
  if (process.platform !== 'linux') return false;
  if (process.env.container) return true;
  if ((await Promise.all(linuxMarkers.map(filename => fs.access(filename).then(() => true, () => false)))).some(Boolean)) return true;

  const [root, initRoot, groups] = await Promise.all([
    fs.stat('/').catch(() => null), fs.stat('/proc/1/root').catch(() => null),
    fs.readFile('/proc/1/cgroup', 'utf8').catch(() => ''),
  ]);
  if (root && initRoot && (root.dev !== initRoot.dev || root.ino !== initRoot.ino)) return true;
  if (/(?:^|[\/.:\-])(?:docker|libpod|kubepods|lxc|containerd)(?:[\/.:\-]|$)/m.test(groups)) return true;

  const detector = await executable('systemd-detect-virt', systemDirs).catch(() => null);
  if (!detector) return false;
  const checks = await Promise.all(['--container', '--chroot'].map(mode =>
    exec(detector, ['--quiet', mode], { timeout: 1000 }).then(() => true, () => false)));
  return checks.some(Boolean);
}

module.exports = { isSamuelRuntime };
