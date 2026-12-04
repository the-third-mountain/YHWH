const { match } = require('./key-names.cjs');
const { commandSource } = require('./bshrc-format.cjs');
const panels = require('../../etc/default/panel-keys.json');

// Portable key modules are ordinary ES modules as well. Exact matching keeps
// custom renderer JavaScript in the renderer and works without evaluating it.
function commandFor(binding, context, { commandsOnly = false } = {}) {
  if (binding?.kind !== 'js' || !binding.command) return;
  const { command, source, when } = binding;
  if ((!source && commandsOnly) || source === commandSource(command, when)) return command;
  const dispatch = /^\/\/ command: ([a-z0-9-]+)\nexport default api => api\.run\(api\.keyContext === 'files' \? '([a-z0-9-]+)' : '\1'\);\n$/.exec(source);
  if (dispatch) return context === 'files' ? dispatch[2] : dispatch[1];
}

function bindingFor(config, combo, context, { markdown = false, terminal = true, commandsOnly = false } = {}) {
  const binding = match(config.keys?.bindings || [], combo, context);
  const command = commandFor(binding, context, { commandsOnly });
  if (context === 'editor' && markdown && !binding?.when && command === 'toggle-terminal' && combo === 'ctrl/b') return;
  let alternate;
  if (combo) for (const [id, spec] of Object.entries(panels)) {
    if (!terminal && spec.panel === 'terminal') continue;
    const custom = config.values['key_' + id];
    if (!binding?.bshrc && combo === (custom || spec.key) && (custom || !binding)) return { combo, kind: 'panel', command: id.replaceAll('_', '-'), spec };
    if (!custom && !binding && combo === spec.alternate) alternate = { combo, kind: 'panel', command: id.replaceAll('_', '-'), spec };
  }
  if (alternate) return alternate;
  const panel = command && panels[command.replaceAll('-', '_')];
  if (panel && (terminal || panel.panel !== 'terminal')) return { combo, kind: 'panel', command, spec: panel, when: binding.when };
  if (!binding?.when && (context === 'terminal' && ['view-mode', 'markdown-source'].includes(command)
    || context === 'editor' && command === 'parent')) return;
  return binding;
}

function effectiveKeys(config, context, options) {
  const combos = new Set((config.keys?.bindings || []).map(binding => binding.combo));
  for (const [id, spec] of Object.entries(panels)) {
    const custom = config.values['key_' + id];
    combos.add(custom || spec.key);
    if (!custom && spec.alternate) combos.add(spec.alternate);
  }
  combos.delete('off');
  return [...combos].map(combo => bindingFor(config, combo, context, options)).filter(Boolean).map(binding => ({
    ...binding, action: binding.kind === 'panel' ? binding.command : commandFor(binding, context),
  }));
}

module.exports = { bindingFor, commandFor, effectiveKeys };
