import { fromEvent, filter } from '../../lib/key-names.cjs';

export function showHotkeys({ modal, active, call, refresh, commands, escape, notice, openFile, newTab, mobile, panelBindings }) {
  let combo = '', advanced = false, directory = '', bindings = active().config.keys?.bindings || [];
  const allBindings = () => [...bindings, ...panelBindings().filter(panel => !bindings.some(binding => binding.combo === panel.combo))];
  const sourceAvailable = binding => binding.filename && (!mobile || binding.bshrc);
  const actions = [...commands.values()]
    .filter(command => !mobile || !['expand-terminal', 'toggle-terminal', 'close-terminal'].includes(command.id) && !command.id.startsWith('terminal-'))
    .sort((a, b) => a.name.localeCompare(b.name));
  const dialog = modal('Keyboard bindings', `
    <div class="hotkeys">
      <div class="key-modes" role="group" aria-label="Search mode"><button data-normal aria-pressed="true">Normal</button><button data-advanced aria-pressed="false">Advanced</button><button data-reload>Reload keys</button></div>
      <label class="field key-normal"><span>Press a keyboard combination</span><input data-capture readonly placeholder="Click here, then press the keys" aria-label="Press a keyboard combination"><small>Escape stops recording. The combination is shown without running it.</small></label>
      <form class="key-advanced" hidden><label class="field"><span>Text, wildcard, /regex/${mobile ? '' : ', or shell command'}</span><input data-query spellcheck="false" placeholder="ctrl · ctrl/*/k · /ctrl.*shift/" aria-label="Advanced key search"></label><div class="key-modes"><button type="button" data-filter>Filter</button>${mobile ? '' : '<button data-shell>Run shell</button><code data-namespace>/</code>'}</div></form>
      ${mobile ? '<p>Bindings are saved in /.bshrc in this workspace. Shell pipelines and executable bindings require a desktop host.</p>' : ''}
      <p class="key-status" role="status"></p>
      <fieldset class="key-edit" hidden><legend>Change binding</legend><label class="field"><span>Interface command</span><select data-action>${actions.map(command => `<option value="${escape(command.id)}">${escape(command.name)}</option>`).join('')}</select></label><label class="field"><span>When focused</span><select data-when><option value="">Any pane</option><option value="files">File list</option>${mobile ? '' : '<option value="terminal">Terminal</option>'}<option value="editor">Editor</option></select></label><div class="key-modes"><button data-bind>Save binding</button><button data-disable>Disable binding</button><button data-reset>Remove override</button></div><small>Disabling masks an inherited binding. Removing your override restores the inherited binding.</small></fieldset>
      <div class="key-results"></div>
      <pre class="key-output" data-output hidden></pre>
      <details><summary>Configuration prefixes</summary><pre>${escape((active().config.keys?.directories || []).join('\n'))}</pre><pre>${escape((active().config.keys?.warnings || []).join('\n'))}</pre></details>
    </div>`);
  const capture = dialog.querySelector('[data-capture]'), query = dialog.querySelector('[data-query]'), status = dialog.querySelector('.key-status');
  const output = dialog.querySelector('[data-output]');
  const nsBindings = () => allBindings().filter(binding => directory.split('/').filter(Boolean).every(part => binding.combo.split('/').includes(part)));
  function render(rows) {
    status.textContent = `${rows.length} binding${rows.length === 1 ? '' : 's'}${combo && !advanced ? ` for ${combo}` : ''}`;
    dialog.querySelector('.key-results').innerHTML = rows.map(binding => `<article class="key-row"><kbd>${escape(binding.combo.replaceAll('/', '+'))}</kbd><span><strong>${escape(commands.get(binding.command)?.name || binding.command || (binding.kind === 'disabled' ? 'Disabled' : binding.kind === 'exec' ? 'Executable' : 'Custom module'))}</strong><small>${escape(binding.kind)} · ${escape(binding.when || 'any focus')}</small><code>${escape(binding.filename || 'bundled')}</code></span>${(advanced || !combo) ? `<button data-edit-binding="${escape(binding.combo)}" aria-label="Change ${escape(binding.combo.replaceAll('/', '+'))}">Change</button>` : ''}${sourceAvailable(binding) ? `<button data-source="${escape(binding.filename)}">Open source</button>` : ''}</article>`).join('') || '<p>No binding. This combination passes through to the focused control.</p>';
    for (const button of dialog.querySelectorAll('[data-edit-binding]')) button.onclick = () => {
      selectCombo(button.dataset.editBinding);
      mode(false);
      dialog.querySelector('[data-action]').focus();
    };
    for (const button of dialog.querySelectorAll('[data-source]')) button.onclick = async () => { dialog.close(); try { await openFile(button.dataset.source, await newTab()); } catch (error) { notice(error.message); } };
    for (const row of dialog.querySelectorAll('.key-row')) {
      const binding = rows[[...row.parentElement.children].indexOf(row)];
      if (binding?.kind !== 'exec' || mobile) continue;
      const button = document.createElement('button'); button.textContent = '--help'; button.title = 'Run this executable with --help'; row.append(button);
      button.onclick = async () => { try { const result = await call('keys:run', active().id, binding.combo, '', true); output.hidden = false; output.textContent = (result.stdout || '') + (result.stderr || '') + (result.code ? `\nExit ${result.code}` : ''); } catch (error) { status.textContent = error.message; } };
    }
  }
  function search() {
    output.hidden = true;
    dialog.querySelector('.key-edit').hidden = advanced || !combo;
    try { render(advanced ? filter(nsBindings(), query.value) : combo ? allBindings().filter(binding => binding.combo === combo) : allBindings()); }
    catch (error) { status.textContent = `Search: ${error.message}.`; }
  }
  function mode(value) {
    advanced = value;
    dialog.querySelector('.key-normal').hidden = value; dialog.querySelector('.key-advanced').hidden = !value;
    dialog.querySelector('[data-normal]').setAttribute('aria-pressed', String(!value)); dialog.querySelector('[data-advanced]').setAttribute('aria-pressed', String(value));
    search(); (value ? query : capture).focus();
  }
  function selectCombo(value) {
    combo = value;
    capture.value = combo.replaceAll('/', '+');
    const binding = allBindings().find(item => item.combo === combo);
    const select = dialog.querySelector('[data-action]');
    select.value = actions.some(action => action.id === binding?.command) ? binding.command : actions[0]?.id || '';
    dialog.querySelector('[data-when]').value = binding?.when || '';
    search();
  }
  capture.addEventListener('keydown', event => {
    event.preventDefault(); event.stopImmediatePropagation();
    if (event.key === 'Escape') { capture.blur(); return; }
    const value = fromEvent(event);
    if (value) selectCombo(value);
  });
  dialog.querySelector('[data-normal]').onclick = () => mode(false);
  dialog.querySelector('[data-advanced]').onclick = () => mode(true);
  query.oninput = search;
  dialog.querySelector('[data-filter]').onclick = search;
  dialog.querySelector('form').onsubmit = async event => {
    event.preventDefault();
    if (mobile) return search();
    try {
      const result = await call('keys:shell', active().id, query.value, directory);
      if (result.directory !== undefined) { directory = result.directory; dialog.querySelector('[data-namespace]').textContent = '/' + directory; }
      output.hidden = false; output.textContent = (result.stdout || '') + (result.stderr || '') + (result.code ? `\nExit ${result.code}` : '');
      status.textContent = 'Command finished.';
    } catch (error) { status.textContent = error.message; }
  };
  dialog.querySelector('[data-reload]').onclick = async () => { try { await call('config:reload'); await refresh(); bindings = active().config.keys?.bindings || []; search(); } catch (error) { status.textContent = error.message; } };
  for (const action of ['bind', 'disable', 'reset']) dialog.querySelector(`[data-${action}]`).onclick = async () => {
    if (!combo) { status.textContent = 'Capture a combination first.'; return; }
    try { await call('keys:save', active().id, combo, action, dialog.querySelector('[data-action]').value, bindings.find(binding => binding.combo === combo) || null, dialog.querySelector('[data-when]').value); await refresh(); bindings = active().config.keys.bindings; selectCombo(combo); status.textContent = ({ bind: 'Binding saved.', disable: 'Binding disabled.', reset: 'Override removed.' })[action]; }
    catch (error) { status.textContent = error.message; }
  };
  search(); capture.focus();
}
