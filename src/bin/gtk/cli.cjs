const path = require('node:path');
const { root } = require('../../lib/paths.cjs');
const { execute } = require('../../lib/cli.cjs');

const help = `Sinammon — YHWH's GTK shell for Cinnamon

Usage: sinammon [PATH] [--theme THEME]
       sinammon --check-runtime
       yhwh open sinammon [PATH]

Without a path, open the calling shell's working directory.
The desktop menu opens the configured default directory.
`;

async function main(argv = process.argv.slice(2)) {
  if (['--help', '-h', 'help'].includes(argv[0])) { process.stdout.write(help); return; }
  const { cjs, env, version } = await require('./runtime.cjs').runtime();
  if (argv.length === 1 && argv[0] === '--check-runtime') { console.log(version); return; }
  try { require.resolve('esbuild'); } catch { throw new Error('Build dependencies are missing. Run make deps in the YHWH checkout.'); }
  const ui = await require('./build.cjs').build();
  const { userDirectory } = require('../../src/yhwh-default/app/config.cjs');
  const profile = path.resolve(env.SINAMMON_DATA_DIR || path.join(userDirectory(), 'state-sinammon'));
  const args = [];
  let positional = false;
  for (let i = 0; i < argv.length; i++) {
    const value = argv[i];
    if (!positional && value === '--') { positional = true; continue; }
    if (!positional && value === '--desktop-launch') args.push(value);
    else if (!positional && /^--(?:theme|cwd|open|tab|universe)(?:=|$)/.test(value)) {
      if (value.includes('=')) args.push(value);
      else {
        if (argv[i + 1] === undefined) throw new Error(value + ' needs a value.');
        args.push(value + '=' + argv[++i]);
      }
    } else {
      if (!positional && value.startsWith('-')) throw new Error('Unknown option: ' + value);
      if (args.some(arg => arg.startsWith('--open='))) throw new Error('Specify one path per launch.');
      args.push('--open=' + value);
    }
  }
  if (!args.includes('--desktop-launch') && env.YHWH_TAB && !args.some(arg => arg.startsWith('--tab='))) args.push('--tab=' + env.YHWH_TAB);
  Object.assign(env, { SINAMMON_ROOT: root, SINAMMON_UI: ui, SINAMMON_PROFILE: profile, SINAMMON_NODE: process.execPath,
    YHWH_NODE: process.execPath, YHWH_INTERFACE: 'sinammon' });
  delete env.ELECTRON_RUN_AS_NODE;
  process.exitCode = await execute(cjs, ['-m', path.join(root, 'src/yhwh-sinammon/app/main.js'), ...args], { env });
}

module.exports = { main };
