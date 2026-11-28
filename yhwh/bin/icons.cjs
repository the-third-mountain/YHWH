#!/usr/bin/env node
// Export the checked-in launcher artwork. ImageMagick is needed only to
// regenerate these assets, never to build, install or run YHWH.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { root } = require('../lib/paths.cjs');

const assets = path.join(root, 'etc/assets');
const background = '#222222';
const disc = `<circle cx="60" cy="60" r="56" fill="${background}" stroke="#383838" stroke-width="2"/>`;
// Redrawn from the hand-lettered WE mark, with heavier strokes for small icons.
const shan = '<path d="M30.5 5 Q30.5 1 34.5 1 L38.5 .5 Q42 0 42 4 V55 L61 54.5 L62 21 Q62 18 65 17.5 L69.5 17 Q73 16.5 73 20 V63 Q73 66.5 69.5 67 L4 68 Q0 68 0 64 L.5 22 Q.5 18.5 4 18 L7.5 17.5 Q11 17 11 20.5 L11.5 56 L30.5 55.5 Z"/>';
const san = '<path d="M101 14 L157 12 M109 34 L148 33 M98 56 L161 54" fill="none" stroke="currentColor" stroke-width="9" stroke-linecap="round"/>';

function launcher(size, backdrop = disc, scale = 1) {
  const x = 60 - 36.5 * scale, y = 60 - 34 * scale;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 120 120">
  <title>YHWH · 山</title>
  ${backdrop}
  <g fill="#f8f4e8" transform="translate(${x} ${y}) scale(${scale})">${shan}</g>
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
fs.writeFileSync(path.join(assets, 'shan-san.svg'), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 166 68">
  <title>Shan San · 山三</title>
  ${shan}
  ${san}
</svg>
`);

const res = path.join(root, 'src/yhwh-mobile/android/app/src/main/res');
for (const [density, scale] of Object.entries({ mdpi: 1, hdpi: 1.5, xhdpi: 2, xxhdpi: 3, xxxhdpi: 4 })) {
  const directory = path.join(res, `mipmap-${density}`);
  for (const name of ['ic_launcher.png', 'ic_launcher_round.png']) render(launcher(48 * scale), path.join(directory, name));
  // The OS masks a separate background. Keep the whole glyph inside the 66dp safe circle.
  render(launcher(108 * scale, '', .65), path.join(directory, 'ic_launcher_foreground.png'));
}
render(launcher(1024, `<rect width="120" height="120" fill="${background}"/>`), path.join(root, 'src/yhwh-mobile/ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png'), true);
console.log('Exported 山 launchers for desktop, Android and iOS, and the 山三 interface mark.');
