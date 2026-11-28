const assert = require('node:assert/strict');
const { levelAt } = require('../lib/levels.cjs');

module.exports = async function checkLevels(page, screenshot) {
  const run = command => page.evaluate(command => window.YHWH.run(command), command);
  const level = id => page.waitForFunction(id => document.body.dataset.level === id, id);
  const welcome = page.locator('.document-content:visible .welcome');
  const heading = welcome.locator('h1');
  const upgrade = page.locator('#upgrade-button'), dialog = page.locator('#dialog');
  const slider = page.locator('#energy');
  const unsteal = dialog.getByRole('button', { name: 'Unsteal Upgrade' });
  const steal = dialog.getByRole('button', { name: 'Steal Upgrade' });
  const defaultWelcome = async () => {
    const text = await welcome.innerText();
    assert.match(text, /Welcome to We\.[\s\S]*Where are you\?[\s\S]*Hey Abe, can I stay with you for a bit\?/);
    assert.doesNotMatch(text, /YHWH level YHWH|four letter word/i);
  };
  const checkAbout = async notes => {
    await page.locator('.titlebar [data-command="about"]').click();
    const text = await dialog.innerText();
    for (const note of notes) assert.ok(text.includes(note), note);
    await dialog.getByRole('button', { name: 'Close dialog' }).click();
  };
  const choose = async (energy, id) => {
    await page.locator('#mode-name').click();
    await dialog.locator(`[data-energy="${energy}"]`).click();
    await level(id);
    assert.equal(await heading.innerText(), id === 'dawkins' ? 'God is a meme.' : 'Welcome to We.');
    assert.doesNotMatch(await welcome.innerText(), /YHWH level/i);
    assert.equal(await page.getByRole('button', { name: `Play ${levelAt(energy).label} YHWH song` }).isVisible(), true);
  };
  const checkPitch = async (address) => {
    await page.locator('.titlebar [data-command="about"]').click();
    await dialog.getByRole('button', { name: 'LD / LM' }).click();
    assert.match(await dialog.innerText(), new RegExp(`^${address}\\.`, 'm'));
    assert.match(await dialog.locator('pre').innerText(), /yhwh ld[^\n]+\ncat plan\nyhwh lm plan/);
    await dialog.locator('img').evaluate(image => image.decode());
    await dialog.getByRole('button', { name: 'Close dialog' }).click();
  };

  await run('new-tab'); await run('focus-document');
  await choose(100, 'genesis');
  const logo = welcome.locator('.logo-signature');
  const originalLogo = await logo.boundingBox();
  const originalHeading = await heading.boundingBox();
  const originalFont = await welcome.evaluate(element => getComputedStyle(element).fontFamily);
  await choose(0, 'dawkins');
  assert.equal(await welcome.locator('h1').innerText(), 'God is a meme.');
  assert.equal(await welcome.locator('.level-copy > :last-child').innerText(), 'The old testament god is the most unpleasant character in all fiction.');
  assert.equal(await welcome.getByRole('link', { name: 'Help poor children in Uganda', exact: true }).getAttribute('href'), 'https://www.kuwasha.net/');
  assert.equal(await logo.count(), 0);
  assert.doesNotMatch(await welcome.innerText(), /YHWH|LD is a two letter/i);
  assert.doesNotMatch(await page.locator('.titlebar').innerText(), /YHWH/i);
  assert.equal(await welcome.evaluate(element => getComputedStyle(element).fontFamily), originalFont);
  assert.equal(await page.evaluate(() => window.YHWH.commands.has('circus')), false);
  assert.equal(await page.evaluate(() => window.YHWH.commands.has('chat')), false);
  await choose(50, 'nietzsche');
  assert.match(await welcome.innerText(), /God is dead\.[\s\S]*It's Over Man\.™/);
  assert.doesNotMatch(await welcome.innerText(), /four letter word/);
  assert.ok(Math.abs((await logo.boundingBox()).x - originalLogo.x) < 1);
  await checkAbout(['Lord is a four letter word.']);
  const widget = page.getByRole('region', { name: 'Nietzsche Family Circus' });
  await widget.waitFor();
  const placement = await widget.getAttribute('data-placement');
  const workspaceWidth = await page.locator('#center-panels').evaluate(element => element.clientWidth);
  assert.equal(placement, workspaceWidth >= 1000 ? 'floating' : 'docked');
  if (placement === 'floating') await widget.getByRole('button', { name: 'Dock', exact: true }).click();
  assert.equal(await widget.getAttribute('data-placement'), 'docked');
  assert.ok(Math.abs((await heading.boundingBox()).x - originalHeading.x) < 1);
  await widget.getByRole('button', { name: 'Float', exact: true }).click();
  assert.equal(await widget.getAttribute('data-placement'), 'floating');
  assert.ok(Math.abs((await heading.boundingBox()).x - originalHeading.x) < 1);
  assert.equal(await page.evaluate(() => localStorage.getItem('yhwh:circus:placement')), 'floating');
  if (workspaceWidth >= 1000) {
    const title = await widget.getByText('Nietzsche Family Circus', { exact: true }).boundingBox();
    await page.mouse.move(title.x + 10, title.y + 7);
    await page.mouse.down();
    await page.mouse.move(title.x - 26, title.y - 25, { steps: 4 });
    await page.mouse.up();
    assert.ok((await widget.getByText('Nietzsche Family Circus', { exact: true }).boundingBox()).x < title.x - 20);
  }
  if (placement === 'docked') await widget.getByRole('button', { name: 'Dock', exact: true }).click();
  await page.locator('#mode-name').click();
  assert.equal(await dialog.locator('[data-command="circus"]').isVisible(), true);
  await dialog.getByRole('button', { name: 'Close dialog' }).click();
  await run('palette');
  await dialog.locator('#palette-search').fill('Nietzsche Family Circus');
  assert.equal(await dialog.locator('[data-palette-command="circus"]').count(), 1);
  await dialog.getByRole('button', { name: 'Close dialog' }).click();
  await choose(80, 'samuel');
  assert.match(await welcome.innerText(), /Dave.*box/i);
  await choose(120, 'exodus');
  assert.match(await welcome.innerText(), /Mo.*b\*sh is burning/i);
  assert.doesNotMatch(await slider.getAttribute('aria-valuetext'), /Free/i);
  await checkPitch('Mo');
  assert.equal(await upgrade.innerText(), '曰');
  await choose(100, 'genesis');
  await defaultWelcome();
  await checkAbout(['God is a four letter word.', 'LD is a four letter word.']);
  await checkPitch('Abe');
  await run('new-tab'); await run('focus-document');
  await defaultWelcome();
  await page.locator('#mode-name').click();
  assert.equal((await dialog.locator('[data-energy="120"]').innerText()).trim(), 'Exodus');
  assert.equal(await dialog.locator('[data-energy="140"]').count(), 0);
  assert.equal(await dialog.locator('[data-command="circus"]').count(), 0);
  assert.equal(await unsteal.count(), 0);
  await dialog.getByRole('button', { name: 'Close dialog' }).click();
  await run('palette');
  await dialog.locator('#palette-search').fill('Nietzsche Family Circus');
  assert.equal(await dialog.locator('[data-palette-command="circus"]').count(), 0);
  await dialog.getByRole('button', { name: 'Close dialog' }).click();

  assert.equal(await upgrade.innerText(), '曰');
  assert.equal(await slider.getAttribute('max'), '4');
  await upgrade.click();
  await dialog.getByRole('heading', { name: 'Upgrade to YHWH Pro!' }).waitFor();
  await dialog.getByText('Set up Stripe', { exact: true }).click();
  assert.equal(await dialog.getByRole('link', { name: /Create Payment Links/ }).isVisible(), true);
  await steal.click();
  await level('yue');
  assert.equal(await upgrade.isVisible(), false);
  assert.equal(await page.locator('#mode-song').isVisible(), false);
  assert.match(await welcome.innerText(), /Welcome to We\.[\s\S]*Welcome to 山三[\s\S]*Hey Josh/i);
  assert.doesNotMatch(await welcome.innerText(), /YHWH level/i);
  assert.deepEqual(await welcome.locator('pre').allTextContents(), [levelAt(140).poem]);
  assert.equal(await page.locator('#file-filter').getAttribute('placeholder'), 'Filter files…');
  assert.equal(await slider.getAttribute('max'), '5');
  const poemStyles = await welcome.locator('pre code').evaluateAll(async blocks => {
    const font = `16px ${getComputedStyle(blocks[0]).fontFamily}`;
    const faces = await document.fonts.load(font);
    const ctx = document.createElement('canvas').getContext('2d');
    ctx.font = font;
    const width = ctx.measureText(' ').width;
    const glyphs = [...new Set(blocks.flatMap(block => [...block.textContent]).filter(char => char.trim()))];
    const han = glyphs.filter(char => /\p{Script=Han}/u.test(char));
    const other = glyphs.filter(char => !han.includes(char));
    const near = (actual, expected) => Math.abs(actual - expected) < .01;
    return {
      loaded: faces.some(face => face.family.includes('Mono for YHWH')),
      fixedWidth: other.every(char => near(ctx.measureText(char).width, width)),
      hanWidth: han.length > 0 && han.every(char => near(3 * ctx.measureText(char).width, 5 * width)),
      styles: blocks.map(block => {
        const { fontFamily, tabSize, whiteSpace } = getComputedStyle(block);
        return { mono: fontFamily.startsWith('"Mono for YHWH"'), tabSize, whiteSpace };
      }),
    };
  });
  assert.equal(poemStyles.loaded, true);
  assert.equal(poemStyles.fixedWidth, true);
  assert.equal(poemStyles.hanWidth, true);
  assert.deepEqual(poemStyles.styles, [{ mono: true, tabSize: '4', whiteSpace: 'pre' }]);
  await slider.press('Home');
  await level('dawkins');
  await slider.press('End');
  await level('yue');
  await slider.press('ArrowLeft');
  await level('exodus');
  await slider.press('ArrowLeft');
  await level('genesis');
  assert.equal(await slider.inputValue(), '3');
  await defaultWelcome();
  await slider.press('End');
  await level('yue');
  if (screenshot) await page.screenshot({ path: screenshot });

  await page.locator('#mode-name').click();
  await unsteal.click();
  await level('exodus');
  assert.equal(await slider.getAttribute('max'), '4');
  assert.equal(await upgrade.innerText(), '曰');
  await page.locator('#mode-name').click();
  assert.equal(await dialog.locator('[data-energy="140"]').count(), 0);
  assert.equal(await unsteal.count(), 0);
  await dialog.getByRole('button', { name: 'Close dialog' }).click();

  await upgrade.click(); await steal.click(); await level('yue');
};
