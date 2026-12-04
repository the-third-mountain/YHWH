// Print shell source commands; each profile runs once in the interactive shell.
const { configLocations, quote } = require('../yhwh-default/app/config.cjs');
const fs = require('node:fs/promises');
const path = require('node:path');
(async () => {
  const lines = [];
  function startup(variable, fallback) {
    lines.push(`__yhwh_rc="\${${variable}:-${fallback}}"`,
      'case "$__yhwh_rc" in /*) ;; *) __yhwh_rc="$YHWH_PREFIX/$__yhwh_rc" ;; esac',
      'if [ "$__yhwh_rc" != "${__yhwh_previous_rc-}" ] && [ -f "$__yhwh_rc" ]; then',
      '  __yhwh_previous_rc=$__yhwh_rc', '  . "$__yhwh_rc"', 'fi');
  }
  for (const { directory: prefix } of await configLocations(process.cwd())) {
    if (!await fs.stat(prefix).then(stat => stat.isDirectory(), () => false)) continue;
    lines.push(`export YHWH_PREFIX=${quote(prefix)}`);
    const profile = path.join(prefix, 'etc/profile');
    lines.push(`[ ! -f ${quote(profile)} ] || . ${quote(profile)}`);
    if (process.argv.includes('--sh')) {
      startup('yhwh_shrc_file', 'etc/shrc');
    } else if (process.argv.includes('--zsh')) {
      startup('yhwh_zshrc_file', 'etc/zshrc');
    } else {
      startup('yhwh_bashrc_file', 'etc/bashrc');
      lines.push('for __yhwh_completion in "$YHWH_PREFIX/${yhwh_completions_directory:-lib/bash/completions}"/*; do [[ ! -f "$__yhwh_completion" ]] || . "$__yhwh_completion"; done');
    }
  }
  lines.push('unset __yhwh_rc __yhwh_previous_rc');
  process.stdout.write(lines.join('\n') + '\n');
})().catch(error => { process.stderr.write(error.message + '\n'); process.exitCode = 1; });
