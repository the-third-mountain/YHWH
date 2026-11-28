const fs = require('node:fs/promises');
const path = require('node:path');
const { etc } = require('../lib/paths.cjs');

// WebView hosts load the same desktop template from a self-contained UI tree.
module.exports = async function webTemplate(directory, entry, { mobile = false } = {}) {
  let html = await fs.readFile(etc('default', 'index.html'), 'utf8');
  if (mobile) html = html.replace('width=device-width, initial-scale=1', 'width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content');
  html = html.replaceAll('../assets/', './assets/').replaceAll('../../var/tmp/yhwh/default/ui/renderer', './' + entry);
  const css = await fs.readFile(etc('default', 'style.css'), 'utf8');
  await Promise.all([
    fs.writeFile(path.join(directory, 'index.html'), html),
    fs.writeFile(path.join(directory, 'style.css'), css.replaceAll('../assets/', './assets/')),
    fs.copyFile(etc('default', 'verse-source.css'), path.join(directory, 'verse-source.css')),
    fs.cp(etc('default', 'fonts'), path.join(directory, 'fonts'), { recursive: true }),
    fs.cp(etc('assets'), path.join(directory, 'assets'), { recursive: true }),
  ]);
};
