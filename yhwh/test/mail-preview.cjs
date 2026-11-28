const assert = require('node:assert/strict');
const { previewMail } = require('../lib/inbox.cjs');

module.exports = async function checkMailPreview(page) {
  const checkbox = page.getByRole('checkbox', { name: 'Developer mode' });
  const label = page.locator('label.developer-mode');
  const catalog = page.getByRole('button', { name: 'All emails', exact: true });
  const picker = page.getByRole('combobox', { name: 'Preview mode' });
  const state = () => page.evaluate(() => localStorage.getItem('yhwh:presence:v1'));
  await page.evaluate(() => window.YHWH.run('inbox'));
  assert.equal(await checkbox.isChecked(), false);
  assert.equal(await label.evaluate(element => element.getBoundingClientRect().right <= innerWidth), true);
  assert.equal(await label.innerText(), 'χρ');
  assert.equal(await catalog.count(), 0);
  await page.clock.setFixedTime(new Date(2027, 0, 15, 22, 10));
  const before = await state();
  await label.click();
  assert.equal(await checkbox.isChecked(), true);
  assert.equal(await label.innerText(), 'ιχ');
  await catalog.click();
  for (const level of ['dawkins', 'nietzsche', 'samuel', 'genesis', 'exodus', 'yue']) {
    await picker.selectOption(level);
    assert.equal(await page.locator('[data-preview-letter]').count(), previewMail(level).length, level);
  }
  await page.locator('[data-preview-letter="seedis"]').click();
  assert.match(await page.locator('.mail-envelope').innerText(), /to Josh[\s\S]+CC:[\s\S]+BCC:/);
  await page.locator('.mail-attachment img').waitFor();
  assert.equal(await page.locator('.mail-message time').count(), 0);
  assert.equal(await page.locator('.mail-message [data-edit-word], .mail-message [data-edit-commentary]').count(), 0);
  await page.locator('[data-mail-back]').click();
  assert.equal(await picker.inputValue(), 'yue');
  await page.locator('[data-preview-letter="name-yue"]').click();
  assert.match(await page.locator('.mail-address').innerText(), /yhwh@thedynamiclinker\.com.*jewvacation@gmail\.com/);
  assert.equal(await state(), before);
  await label.click();
  assert.equal(await page.locator('[data-mail-preview]').count(), 0);
  assert.equal(await catalog.count(), 0);
  await label.click();
  await page.reload();
  await page.waitForFunction(() => window.YHWH?.active());
  assert.equal(await checkbox.isChecked(), true);
  await label.click();
};
