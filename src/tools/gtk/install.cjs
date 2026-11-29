const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const { root, share } = require('../../lib/paths.cjs');

const id = 'com.thedynamiclinker.Sinammon';
const value = text => text.replace(/\\/g, '\\\\').replace(/\n/g, '\\n').replace(/\r/g, '\\r');
const argument = text => '"' + value(text.replace(/[\\"$`]/g, '\\$&')).replace(/%/g, '%%') + '"';

async function install() {
  const directory = path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(), '.local/share'), 'applications');
  const entry = path.join(directory, id + '.desktop');
  const executable = path.join(root, 'bin', 'sinammon');
  const contents = `[Desktop Entry]
Type=Application
Name=Sinammon
Comment=The YHWH workspace and shell for Cinnamon
Exec=${argument(executable)} --desktop-launch %f
TryExec=${value(executable)}
Icon=${value(share('assets', 'icon.svg'))}
Terminal=false
Categories=Utility;TextEditor;
Keywords=Shell;Terminal;Markdown;Files;
StartupNotify=true
StartupWMClass=${id}
`;
  await fs.mkdir(directory, { recursive: true });
  const staging = await fs.mkdtemp(path.join(directory, '.sinammon-'));
  try {
    const source = path.join(staging, id + '.desktop');
    await fs.writeFile(source, contents);
    try { await fs.link(source, entry); }
    catch (error) {
      if (error.code !== 'EEXIST') throw error;
      if (!(await fs.lstat(entry)).isFile() || await fs.readFile(entry, 'utf8') !== contents)
        throw new Error('A different desktop entry already exists at ' + entry);
    }
  } finally {
    await fs.rm(staging, { recursive: true, force: true });
  }
  console.log('Sinammon desktop app: ' + entry);
}

install().catch(error => { console.error('Sinammon installation: ' + error.message); process.exitCode = 1; });
