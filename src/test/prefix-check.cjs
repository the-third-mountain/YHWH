// Run explicitly with a disposable HOME.
const fs = require('node:fs/promises');
const { openSync, closeSync, readFileSync } = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { root } = require('../lib/paths.cjs');

(async () => {
  const home = await fs.mkdtemp(path.join(os.tmpdir(), 'yhwh prefix test '));
  try {
    const runtime = path.join(home, 'electron'), capture = path.join(home, 'launch.json');
    await fs.writeFile(runtime, '#!/usr/bin/env node\nrequire("node:fs").writeFileSync(process.env.CAPTURE, JSON.stringify(process.argv.slice(2)));\n', { mode: 0o755 });
    const env = { ...process.env, HOME: home, XDG_DATA_HOME: path.join(home, 'desktop'), YHWH_ELECTRON: runtime, CAPTURE: capture };
    const stdout = path.join(home, 'stdout'), stderr = path.join(home, 'stderr');

    function run(command, args, expected = 0, options = {}) {
      const out = openSync(stdout, 'w'), err = openSync(stderr, 'w');
      try {
        const result = spawnSync(command, args, { cwd: root, env, stdio: ['ignore', out, err], ...options });
        if (result.error) throw result.error;
        assert.equal(result.status, expected, readFileSync(stderr, 'utf8') + readFileSync(stdout, 'utf8'));
        return readFileSync(stdout, 'utf8');
      } finally {
        closeSync(out);
        closeSync(err);
      }
    }

    const world = path.join(home, 'world'), bin = path.join(world, 'bin');
    await fs.mkdir(bin, { recursive: true });
    await fs.writeFile(path.join(bin, 'yhwh'), 'unrelated');
    run('make', ['develop'], 2);
    assert.equal(await fs.readFile(path.join(bin, 'yhwh'), 'utf8'), 'unrelated');
    await fs.unlink(path.join(bin, 'yhwh'));

    // An older installation can be replaced after its recorded paths are verified.
    const metadata = path.join(world, 'var/lib/yhwh');
    await fs.mkdir(metadata, { recursive: true });
    const retired = '../lib/node_modules/yhwh-system/bin/yhwh-retired';
    await fs.symlink(retired, path.join(bin, 'yhwh-retired'));
    const entries = Object.fromEntries(['bin', 'var', 'var/lib', 'var/lib/yhwh'].map(name => [name, { directory: true }]));
    entries['bin/yhwh-retired'] = { link: retired };
    await fs.writeFile(path.join(metadata, 'installed.json'), JSON.stringify({ owner: 'yhwh-system', entries }));
    run('make', ['develop']);
    await assert.rejects(fs.lstat(path.join(bin, 'yhwh-retired')), { code: 'ENOENT' });
    for (const directory of ['bin', 'etc', 'lib', 'share', 'src'])
      assert.equal(await fs.realpath(path.join(world, directory)), path.join(root, directory));
    assert.match(await fs.readFile(path.join(metadata, 'world'), 'utf8'), /\tdevelop\n$/);
    assert.match(run(path.join(bin, 'yhwh'), ['--help']), /Usage: yhwh/);

    run('make', ['install']);
    const sinai = path.join(world, 'mnt/sinai'), command = path.join(sinai, 'bin/yhwh');
    assert.match(await fs.readFile(path.join(sinai, 'var/lib/yhwh/world'), 'utf8'), /\tinstall\n$/);
    for (const directory of ['bin', 'etc', 'lib', 'share', 'src'])
      assert.equal(await fs.realpath(path.join(sinai, directory)), path.join(sinai, directory));
    assert.match(run(command, ['--help']), /Usage: yhwh/);
    assert.match(run(path.join(sinai, 'bin/review'), ['--help']), /usage:/);
    assert.match(run(command, ['completion', 'bash']), /complete -F _yhwh_complete yhwh/);

    const mock = path.join(home, 'bin');
    await fs.mkdir(mock);
    const tar = run('sh', ['-c', 'command -v tar']).trim();
    await fs.writeFile(path.join(mock, 'tar'), '#!/bin/sh\n[ "$1" != -xzf ] || exit 41\nexec "$TEST_TAR" "$@"\n', { mode: 0o755 });
    run('make', ['install'], 2, { env: { ...env, TEST_TAR: tar, PATH: mock + path.delimiter + env.PATH } });
    assert.match(run(command, ['--help']), /Usage: yhwh/);

    for (const variant of ['default', 'three']) {
      run(command, ['open', variant], 0, { cwd: home });
      const args = JSON.parse(await fs.readFile(capture, 'utf8'));
      assert.equal(path.resolve(args[0]), path.join(sinai, 'src', 'yhwh-' + variant));
    }

    const relocated = path.join(home, 'relocated');
    await fs.rename(sinai, relocated);
    assert.match(run(path.join(relocated, 'bin/yhwh'), ['--version']), /^\d+\.\d+\.\d+/);
    await fs.rename(relocated, sinai);

    // Reinstall the links without disturbing the nested standalone prefix.
    run('make', ['develop']);
    assert.match(run(command, ['--help']), /Usage: yhwh/);
    const note = path.join(world, 'human-notes.txt');
    await fs.writeFile(note, 'preserve me');
    run('make', ['uninstall'], 2);
    assert.equal(await fs.readFile(note, 'utf8'), 'preserve me');
    await fs.unlink(note);

    const saved = path.join(home, 'saved-world');
    await fs.rename(world, saved);
    await fs.symlink(saved, world);
    run('make', ['uninstall'], 2);
    assert.ok(await fs.stat(path.join(saved, 'bin')));
    await fs.unlink(world);
    await fs.rename(saved, world);
    run('make', ['uninstall', 'PREFIX=' + path.join(home, 'wrong')], 2);
    run('make', ['uninstall']);
    await assert.rejects(fs.lstat(world), { code: 'ENOENT' });
    assert.ok(await fs.stat(path.join(root, 'bin/yhwh')));
    run('make', ['uninstall']);
    console.log('PASS: prefix layout, legacy migration, relocation, failed install recovery, and guarded uninstall.');
  } finally {
    await fs.rm(home, { recursive: true, force: true });
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
