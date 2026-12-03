const fs = require('node:fs');
const files = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { randomUUID } = require('node:crypto');

const uid = process.getuid?.();
const windowName = /^\d{13}-[a-f\d-]{36}\.json$/;

function registry(create = false) {
  const directory = path.join(process.env.XDG_RUNTIME_DIR || os.tmpdir(), `yhwh-sessions-${uid ?? 'user'}`);
  if (create) {
    try { fs.mkdirSync(directory, { mode: 0o700 }); }
    catch (error) { if (error.code !== 'EEXIST') throw error; }
  }
  let info;
  try { info = fs.lstatSync(directory); }
  catch (error) { if (error.code === 'ENOENT') return; throw error; }
  if (!info.isDirectory() || (uid !== undefined && (info.uid !== uid || (info.mode & 0o077))))
    throw new Error(`YHWH’s session directory must be private: ${directory}`);
  return directory;
}

function openWindow() {
  const directory = registry(true);
  const id = `${Date.now()}-${randomUUID()}`;
  const filename = path.join(directory, `${id}.json`);
  const staging = `${filename}.tmp`;
  return {
    id,
    update(tabs) {
      try {
        fs.writeFileSync(staging, JSON.stringify({ pid: process.pid, tabs }), { mode: 0o600, flag: 'wx' });
        fs.renameSync(staging, filename);
      } finally { fs.rmSync(staging, { force: true }); }
    },
    close() { fs.rmSync(filename, { force: true }); },
  };
}

function liveProcess(pid) {
  if (!Number.isSafeInteger(pid) || pid <= 0) return false;
  try { process.kill(pid, 0); return true; }
  catch (error) { return error.code === 'EPERM'; }
}

async function windows() {
  const directory = registry();
  if (!directory) return [];
  const entries = (await files.readdir(directory, { withFileTypes: true }))
    .filter(entry => entry.isFile() && windowName.test(entry.name)).map(entry => entry.name).sort();
  const records = await Promise.all(entries.map(async name => {
    try {
      const record = JSON.parse(await files.readFile(path.join(directory, name), 'utf8'));
      if (!liveProcess(record.pid) || !Array.isArray(record.tabs)) return;
      const tabs = record.tabs.filter(tab => tab && typeof tab.id === 'string' && path.isAbsolute(tab.cwd || '') &&
        path.isAbsolute(tab.anchor || '') && path.basename(tab.anchor) === '@');
      return { id: name.slice(0, -5), tabs };
    } catch (error) {
      if (error.code !== 'ENOENT' && !(error instanceof SyntaxError)) throw error;
    }
  }));
  return records.filter(Boolean);
}

module.exports = { openWindow, windows };
