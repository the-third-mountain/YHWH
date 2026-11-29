import { readFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';

export async function verseCSS(filename) {
  const css = await readFile(filename, 'utf8');
  const faces = [...css.matchAll(/url\("((?:\.\.\/\.\.\/share\/yhwh\/)?fonts\/[^"\n]+\.ttf)"\)/g)];
  const inline = await Promise.all(faces.map(async ([rule, font]) => {
    const data = await readFile(join(dirname(filename), font));
    return [rule, `url(data:font/ttf;base64,${data.toString('base64')})`];
  }));
  return inline.reduce((result, [rule, data]) => result.replace(rule, data), css);
}
