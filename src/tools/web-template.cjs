const fs = require('node:fs/promises');
const path = require('node:path');
const { etc, share } = require('../lib/paths.cjs');

// WebView hosts load the same desktop template from a self-contained UI tree.
module.exports = async function webTemplate(directory, entry, { mobile = false } = {}) {
  let html = await fs.readFile(etc('default', 'index.html'), 'utf8');
  if (mobile) html = html.replace('width=device-width, initial-scale=1', 'width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content');
  const localAssets = source => source.replaceAll('../../share/yhwh/', './');
  html = localAssets(html).replaceAll('../../var/tmp/yhwh/default/ui/renderer', './' + entry);
  await Promise.all([
    fs.writeFile(path.join(directory, 'index.html'), html),
    ...['style.css', 'verse-source.css'].map(async file => {
      const css = await fs.readFile(etc('default', file), 'utf8');
      await fs.writeFile(path.join(directory, file), localAssets(css));
    }),
    ...['assets', 'fonts'].map(name => fs.cp(share(name), path.join(directory, name), { recursive: true })),
  ]);
};
