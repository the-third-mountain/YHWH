const { execFile } = require('node:child_process');
const { promisify } = require('node:util');
const os = require('node:os');
const path = require('node:path');

const exec = promisify(execFile);
const ansi = ['black', 'red', 'green', 'yellow', 'blue', 'magenta', 'cyan', 'white',
  'brightBlack', 'brightRed', 'brightGreen', 'brightYellow', 'brightBlue', 'brightMagenta', 'brightCyan', 'brightWhite'];
const colors = {
  background: 'background', foreground: 'foreground', 'cursor-color': 'cursor', 'cursor-text': 'cursorAccent',
  'selection-background': 'selectionBackground', 'selection-foreground': 'selectionForeground',
};

function parseAppearance(config) {
  const options = {}, theme = {}, fonts = [], extendedAnsi = [];
  let fontSize;
  for (const line of config.split(/\r?\n/)) {
    const match = /^([\w-]+)\s*=\s*(.*?)\s*$/.exec(line);
    if (!match) continue;
    const [, key, value] = match;
    if (Object.hasOwn(colors, key) && /^#?[\da-f]{6}$/i.test(value)) theme[colors[key]] = '#' + value.replace(/^#/, '');
    if (key === 'palette') {
      const entry = /^(\d{1,3})\s*=\s*#?([\da-f]{6})$/i.exec(value);
      if (!entry) continue;
      const index = Number(entry[1]), color = '#' + entry[2];
      if (index < ansi.length) theme[ansi[index]] = color;
      else if (index < 256) extendedAnsi[index - ansi.length] = color;
    }
    if (key === 'font-family' && value && value !== '""') fonts.push(JSON.stringify(value.replace(/^"(.*)"$/, '$1')));
    if (key === 'font-size' && Number(value) > 0) fontSize = Math.max(12, Math.min(28, Math.round(Number(value) * 4 / 3)));
    if (key === 'cursor-style' && ['block', 'bar', 'underline'].includes(value)) options.cursorStyle = value;
    if (key === 'cursor-style-blink' && ['true', 'false'].includes(value)) options.cursorBlink = value === 'true';
    if (key === 'bold-color') options.drawBoldTextInBrightColors = value === 'bright';
  }
  if (fonts.length) options.fontFamily = [...fonts, 'monospace'].join(', ');
  if (extendedAnsi.length) theme.extendedAnsi = extendedAnsi;
  return { options, theme, fontSize };
}

async function ghosttyAppearance() {
  const home = os.homedir();
  const programs = ['ghostty'];
  if (process.platform === 'darwin') {
    const app = 'Applications/Ghostty.app/Contents/MacOS/ghostty';
    programs.push(path.join(home, app), path.join('/', app));
  }
  for (const program of programs) {
    try {
      const { stdout } = await exec(program, ['+show-config'], { cwd: home, timeout: 2000, maxBuffer: 512 * 1024 });
      return parseAppearance(stdout);
    } catch {}
  }
}

module.exports = { ghosttyAppearance };
