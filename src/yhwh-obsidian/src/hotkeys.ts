import { Modal, Platform, Setting } from 'obsidian';
import type YHWH from './main';
import { parent } from './core';
import { CONSOLE, NAV, Navigator } from './views';

type Pane = '' | 'files' | 'editor' | 'terminal';
type Edit = 'bind' | 'disable' | 'reset';
type Binding = { combo: string; filename: string; command: string; kind: 'disabled' | 'js'; when: Pane };
type Location = { pane: Pane; navigator?: Navigator; mailBack?: () => void };

const { fromEvent } = require('../../lib/key-names.cjs') as { fromEvent(event: KeyboardEvent): string };
const { parseBindings, updateBinding } = require('../../lib/bshrc-format.cjs') as {
  parseBindings(source: string, filename: string): Binding[];
  updateBinding(source: string, combo: string, action: Edit, command: string, when: Pane): string;
};

const inherited = new Map<string, [string, Pane]>([
  ['f12', ['hotkeys', '']],
  ['alt/shift/slash', ['hotkeys', '']],
  ['ctrl/alt/shift/k', ['hotkeys', '']],
  ['shift/slash', ['hotkeys', 'files']],
  ['alt/left', ['back', 'files']],
  ['alt/right', ['forward', 'files']],
  ['alt/up', ['parent', 'files']],
  ['alt/home', ['home', 'files']],
  ['ctrl/shift/n', ['new-directory', 'files']],
  ['ctrl/1', ['files-view-icons', 'files']],
  ['ctrl/2', ['files-view-list', 'files']],
  ['f2', ['files-rename', 'files']],
]);

export function installHotkeys(plugin: YHWH) {
  const { app } = plugin;
  const host = Platform.isDesktopApp && ['linux', 'darwin'].includes(process.platform);
  const filename = host ? '~/.bshrc' : '.bshrc';
  const mailViews = new WeakMap<Element, () => void>();
  let bindings: Binding[] = [], dialog: Modal | undefined, loadGeneration = 0;

  function cli(args: string[]) {
    const { execFile } = require('node:child_process') as typeof import('node:child_process');
    return new Promise<string>((resolve, reject) => {
      execFile('yhwh', ['keys', 'bshrc', ...args], { timeout: 5000, maxBuffer: 8 * 1024 * 1024 }, (error, stdout, stderr) => {
        if (!error) resolve(stdout);
        else reject(new Error(error.code === 'ENOENT' ? 'Install yhwh on PATH to edit ~/.bshrc.' : stderr.trim() || error.message));
      });
    });
  }

  async function vaultSource() {
    const adapter = app.vault.adapter;
    const stat = await adapter.stat(filename);
    if (!stat) return '';
    if (stat.type !== 'file' || stat.size > 1024 * 1024) throw new Error('.bshrc must be a text file of up to 1 MiB.');
    return adapter.read(filename);
  }

  async function reload() {
    const generation = ++loadGeneration;
    const found = host ? JSON.parse(await cli(['list'])) as Binding[] : parseBindings(await vaultSource(), filename);
    if (generation === loadGeneration) bindings = found;
  }

  async function save(combo: string, action: Edit, command: string, pane: Pane, expected: Binding | null) {
    if (host) {
      const args = [action, combo];
      if (action === 'bind') args.push(command, ...(pane ? [pane] : []));
      await cli([...args, '--expect=' + JSON.stringify(expected)]);
    } else {
      const adapter = app.vault.adapter;
      const edit = (source: string) => {
        if (source.length > 1024 * 1024) throw new Error('.bshrc exceeds 1 MiB.');
        const current = parseBindings(source, filename).find(binding => binding.combo === combo) || null;
        if (JSON.stringify(current) !== JSON.stringify(expected)) throw new Error('This binding changed on disk. Reload keys before editing.');
        return updateBinding(source, combo, action, command, pane);
      };
      if (typeof adapter.process === 'function' && await adapter.exists(filename)) await adapter.process(filename, edit);
      else {
        const source = await vaultSource();
        const next = edit(source);
        if (next !== source) await adapter.write(filename, next);
      }
    }
    await reload();
  }

  const actions: Record<string, [string, (location: Location) => unknown]> = {
    hotkeys: ['Keyboard bindings', location => open(location)],
    inbox: ['Inbox', () => plugin.emails()],
    back: ['Back', ({ mailBack }) => mailBack ? mailBack() : plugin.goHistory(-1)],
    forward: ['Forward', () => plugin.goHistory(1)],
    home: ['Vault root', () => plugin.go('')],
    parent: ['Parent directory', () => plugin.go(parent(plugin.folder))],
    'anchor-directory': ['Go to @', () => plugin.go(plugin.anchor)],
    refresh: ['Reload folder configuration', () => plugin.go(plugin.folder)],
    'new-file': ['New file', () => plugin.newFile()],
    'new-directory': ['New folder', () => plugin.newFolder()],
    'expand-files': ['Maximize or restore Files', () => plugin.toggleFilesFocus()],
    'focus-files': ['Focus Files', async () => app.workspace.setActiveLeaf(await plugin.show(NAV), { focus: true })],
    'focus-terminal': ['Focus vault console', async () => app.workspace.setActiveLeaf(await plugin.show(CONSOLE), { focus: true })],
    'focus-editor': ['Focus document', () => plugin.focusDocument()],
    'files-view-icons': ['Icon view', ({ navigator }) => navigator?.changeView(true)],
    'files-view-list': ['List view', ({ navigator }) => navigator?.changeView(false)],
    'files-rename': ['Rename selected file', ({ navigator }) => navigator?.renameSelected()],
  };

  function resolve(combo: string, location: Location) {
    const override = bindings.find(binding => binding.combo === combo && (!binding.when || binding.when === location.pane));
    if (override) return override.command;
    if (combo === 'alt/left' && location.mailBack) return 'back';
    const fallback = inherited.get(combo);
    return fallback && (!fallback[1] || fallback[1] === location.pane) ? fallback[0] : '';
  }

  async function open(location: Location = { pane: '' }) {
    if (dialog) return;
    const modal = dialog = new Modal(app);
    modal.setTitle('Keyboard bindings');
    modal.onClose = () => { dialog = undefined; };
    const el = modal.contentEl;
    el.createEl('p', { text: host ? 'Bindings are saved in ~/.bshrc.' : 'Bindings are saved in .bshrc at the vault root.' });
    let combo = '', expected: Binding | null = null, loading = true;
    const capture = el.createEl('input', { attr: { 'aria-label': 'Press a keyboard combination', placeholder: 'Press a keyboard combination', readonly: '' } });
    const status = el.createEl('p', { attr: { role: 'status' } });
    const controls = el.createDiv();
    const actionSelect = controls.createEl('select', { attr: { 'aria-label': 'Interface command' } });
    for (const [id, [name]] of Object.entries(actions).sort(([, a], [, b]) => a[0].localeCompare(b[0]))) actionSelect.add(new Option(name, id));
    const paneSelect = controls.createEl('select', { attr: { 'aria-label': 'When focused' } });
    for (const [pane, label] of [['', 'Any pane'], ['files', 'Files'], ['editor', 'Editor'], ['terminal', 'Vault console']]) paneSelect.add(new Option(label, pane));
    const row = new Setting(controls);
    async function edit(action: Edit) {
      if (!combo) return;
      controls.hidden = true;
      try {
        await save(combo, action, actionSelect.value, paneSelect.value as Pane, expected);
        render();
        status.textContent = ({ bind: 'Binding saved.', disable: 'Binding disabled.', reset: 'Override removed.' })[action];
      } catch (error) { status.textContent = (error as Error).message; }
      finally { controls.hidden = false; }
    }
    row.addButton(button => button.setButtonText('Save binding').setCta().onClick(() => edit('bind')));
    row.addButton(button => button.setButtonText('Disable binding').onClick(() => edit('disable')));
    row.addButton(button => button.setButtonText('Remove override').onClick(() => edit('reset')));
    new Setting(el).addButton(button => button.setButtonText('Reload keys').onClick(refresh));

    function render() {
      controls.hidden = loading || !combo;
      expected = bindings.find(binding => binding.combo === combo) || null;
      const command = resolve(combo, location);
      status.textContent = !combo ? '' : expected?.kind === 'disabled' ? 'Disabled'
        : command ? actions[command]?.[0] || command : 'No binding';
      if (expected) status.append(' · ' + expected.filename);
      actionSelect.value = Object.hasOwn(actions, expected?.command || command) ? expected?.command || command : 'focus-files';
      paneSelect.value = expected?.when || '';
    }
    async function refresh() {
      loading = true;
      controls.hidden = true;
      try {
        await reload();
        loading = false;
        render();
        if (combo) actionSelect.focus();
      } catch (error) { status.textContent = (error as Error).message; }
    }
    capture.addEventListener('keydown', event => {
      event.preventDefault(); event.stopImmediatePropagation();
      if (event.key === 'Escape') { modal.close(); return; }
      const key = fromEvent(event);
      if (key) {
        combo = key;
        capture.value = key.replaceAll('/', '+');
        render();
        if (!loading) actionSelect.focus();
      }
    });
    controls.hidden = true;
    modal.open();
    capture.focus();
    await refresh();
  }

  function dispatch(event: KeyboardEvent, location: Location) {
    const target = event.target as HTMLElement | null;
    if (!target?.closest || event.defaultPrevented || event.isComposing) return true;
    const combo = fromEvent(event);
    if (combo === 'shift/slash' && target.closest('input, textarea, select, [contenteditable]')) return true;
    const command = resolve(combo, location);
    if (!Object.hasOwn(actions, command)) return true;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (!event.repeat) plugin.run(() => actions[command][1](location));
    return false;
  }

  plugin.registerDomEvent(document, 'keydown', event => {
    const target = event.target as HTMLElement | null;
    if (!target?.closest) return;
    const modal = target.closest('.modal');
    const mailBack = modal ? mailViews.get(modal) : undefined;
    if (modal && !mailBack) return;
    const workspaceLeaf = target.closest('.workspace-leaf');
    const files = app.workspace.getLeavesOfType(NAV)
      .find(leaf => leaf.view instanceof Navigator && leaf.view.containerEl.contains(target));
    const navigator = files?.view instanceof Navigator ? files.view : undefined;
    const type = workspaceLeaf?.querySelector('.workspace-leaf-content')?.getAttribute('data-type');
    const pane = navigator ? 'files' : type === CONSOLE ? 'terminal' : workspaceLeaf ? 'editor' : '';
    dispatch(event, { pane, navigator, mailBack });
  }, true);
  plugin.registerDomEvent(window, 'focus', () => void reload().catch(() => {}));
  void reload().catch(() => {});
  return { open, dispatch, registerMail: (modal: Modal, back: () => void) => mailViews.set(modal.modalEl, back) };
}
