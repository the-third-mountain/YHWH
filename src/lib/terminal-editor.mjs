import { EditorState, EditorSelection } from '@codemirror/state';
import { defaultKeymap } from '@codemirror/commands';
import { markdown } from '@codemirror/lang-markdown';
import { markdownCommands } from './markdown-edits.mjs';
import { formatText } from './format-text.mjs';
import names from './key-names.cjs';

const lineCommands = new Set(['moveLineUp', 'moveLineDown', 'copyLineUp', 'copyLineDown', 'deleteLine']);
const native = defaultKeymap.filter(item => lineCommands.has(item.run?.name));
const combo = key => names.canonical(key.replace(/^Mod-/, 'ctrl-').replace('-Mod-', '-ctrl-').replaceAll('-', '/'));
const bindings = list => Object.fromEntries(list.map(item => [combo(item.key), item.run]));
const common = bindings(native), markdownOnly = bindings(markdownCommands);

export const editorKeys = { all: Object.keys(common), markdown: Object.keys(markdownOnly) };

// Python buffer offsets count code points, while CodeMirror counts UTF-16 units.
function utf16(text, offset) {
  let index = 0;
  for (const char of text) {
    if (offset-- === 0) break;
    index += char.length;
  }
  return index;
}
function unicode(text, end) {
  let result = 0, index = 0;
  for (const char of text) {
    if (index >= end) break;
    index += char.length;
    result++;
  }
  return result;
}

export async function edit({ text, anchor, head, key, language }) {
  if (key === 'format') return { text: await formatText(text, language), anchor, head };
  const command = (language === 'markdown' && markdownOnly[key]) || common[key];
  if (!command) throw new Error('Unknown editor key.');
  let state = EditorState.create({ doc: text, selection: EditorSelection.single(utf16(text, anchor), utf16(text, head)),
    extensions: language === 'markdown' ? [markdown()] : [] });
  command({ get state() { return state; }, dispatch(...spec) { state = state.update(...spec).state; } });
  const result = state.doc.toString(), selection = state.selection.main;
  return { text: result, anchor: unicode(result, selection.anchor), head: unicode(result, selection.head) };
}
