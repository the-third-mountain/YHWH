#!/usr/bin/env node
// Export the checked-in launcher artwork. ImageMagick is needed only to
// regenerate these assets, never to build, install or run YHWH.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { root } = require('../lib/paths.cjs');

const assets = path.join(root, 'etc/assets');
const background = '#1b1b20';
const disc = `<circle cx="60" cy="60" r="56" fill="${background}"/>`;
const source = fs.readFileSync(path.join(assets, 'shan-san.svg'), 'utf8');
const [, width, height] = source.match(/viewBox="0 0 (\d+) (\d+)"/);
const [mark] = source.match(/<g\b[\s\S]+<\/g>/);

function launcher(size, backdrop = disc, markWidth = 88) {
  const scale = markWidth / Number(width);
  const x = (120 - markWidth) / 2, y = (120 - Number(height) * scale) / 2;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 120 120">
  <title>YHWH · 山三</title>
  ${backdrop}
  <g fill="#fff" stroke="#fff" stroke-width="5" stroke-linejoin="round" transform="translate(${x} ${y}) scale(${scale})">
    ${mark}
  </g>
</svg>
`;
}
function render(svg, filename, opaque = false) {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'yhwh-icons-'));
  try {
    const source = path.join(directory, 'icon.svg');
    fs.writeFileSync(source, svg);
    const result = spawnSync('magick', ['-background', 'none', `MSVG:${source}`, '-strip', '-depth', '8', opaque ? `PNG24:${filename}` : filename], { stdio: ['ignore', 'inherit', 'inherit'] });
    if (result.error) throw new Error('Install ImageMagick to regenerate launcher assets: ' + result.error.message);
    if (result.status !== 0) throw new Error(`Could not render ${filename}`);
  } finally {
    fs.rmSync(directory, { recursive: true, force: true });
  }
}
const desktop = launcher(1024);
for (const id of ['yhwh', 'yhwh-development']) fs.writeFileSync(path.join(root, '../usr/share/icons/hicolor/scalable/apps', `${id}.svg`), desktop);
for (const name of ['icon.svg', 'icon-development.svg']) fs.writeFileSync(path.join(assets, name), desktop);
render(launcher(512), path.join(assets, 'icon.png'));
fs.copyFileSync(path.join(assets, 'icon.png'), path.join(assets, 'icon-development.png'));

const res = path.join(root, 'src/yhwh-mobile/android/app/src/main/res');
for (const [density, scale] of Object.entries({ mdpi: 1, hdpi: 1.5, xhdpi: 2, xxhdpi: 3, xxxhdpi: 4 })) {
  const directory = path.join(res, `mipmap-${density}`);
  for (const name of ['ic_launcher.png', 'ic_launcher_round.png']) render(launcher(48 * scale), path.join(directory, name));
  // The OS masks a separate background. Keep the whole mark inside the 66dp safe circle.
  render(launcher(108 * scale, '', 62), path.join(directory, 'ic_launcher_foreground.png'));
}
render(launcher(1024, `<rect width="120" height="120" fill="${background}"/>`), path.join(root, 'src/yhwh-mobile/ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png'), true);
console.log('Exported the original 山三 mark for desktop, Android and iOS launchers.');
