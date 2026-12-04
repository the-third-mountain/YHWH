# Keyboard bindings are files

The desktop, Three and Shaddai clients read bindings from ordinary prefix directories.
The default shell prefix is `~/.yhwh`. The existing app configuration lives in
`${XDG_CONFIG_HOME:-~/.config}/yhwh`; `YHWH_CONFIG_HOME` can select another location.
The app inherits its shipped bindings directly. An empty file in the user's `etc/keys`
disables an inherited binding. Existing custom files retain priority. Unmodified copies
of the retired terminal-tab defaults still upgrade to the current app-tab bindings.

The layers, from least to most specific, are:

1. Shipped `etc/keys`.
2. `/etc/yhwh/etc/keys` (`YHWH_SYSTEM_CONFIG` selects another system prefix).
3. `~/.config/yhwh/etc/keys`.
4. `~/.yhwh/etc/keys` or the prefix selected by `YHWH_USER_PREFIX`.
5. Each existing ancestor `.yhwh/etc/keys`, starting at `/` and ending at the
   current directory. A deeper directory overrides its ancestors.
6. Key directives in `~/.bshrc`. A later line for the same chord wins.

No directory is created in a browsed project. A `.yhwh` prefix is optional.
Tab changes and directory navigation select the corresponding configuration.
**Reload keys**, F5, or **Reload configuration and keys** in the command palette
reread external changes without closing the app or discarding editor buffers.
Profile changes are included in that reload. Shells source their prefix startup
files when they start and can source additional files through a directory hook.
The shell environment retains its ordinary lifetime when leaving a directory.

Shaddai uses the same shipped bindings, overrides, and pane-specific actions.
Its extra console shortcuts live in `etc/shaddai/config.toml`. Executable bindings
receive the same tab-separated context. The terminal runs portable `api.run('command')`
modules, including the Files alternatives on Ctrl+1 and Ctrl+2. A shortcut involving
modifiers depends on the outer terminal sending a distinct sequence. For example,
classic terminals send the same byte for Ctrl+I and Tab. CSI-u or modifyOtherKeys can
send those chords distinctly.

## Names and behavior

`ctrl/alt/k.js` and `alt/ctrl/k.js` mean the same combination. Modifier names
are `ctrl`, `alt`, `shift`, and `meta`; their order is irrelevant. The last
component names one key. Examples include `ctrl/b`, `ctrl/shift/tab.js`,
`alt/up.js`, and `f5.js`. Punctuation has filesystem-safe names such as
`comma`, `backtick`, `slash`, `backslash`, `period`, `plus`, and `space`.

An executable file is a program, regardless of its suffix. Executable symlinks
work too. A script includes a shebang and executable permission, for example:

```sh
mkdir -p ~/.config/yhwh/etc/keys/ctrl/alt
cat > ~/.config/yhwh/etc/keys/ctrl/alt/u <<'SH'
#!/bin/sh
printf 'Current directory: %s\n' "$PWD"
cat
SH
chmod +x ~/.config/yhwh/etc/keys/ctrl/alt/u
```

The app executes it in the tab's physical working directory. Stdin is a
tab-separated list of context lines: `cwd`, `file`, and repeated `selected`
paths. `YHWH_KEY`, `YHWH_TAB`, and `YHWH_PREFIX` (the binding’s owning prefix) are
environment variables.
The resolved profile environment is inherited. Stdout, stderr, and a nonzero
exit status appear in a plain-text dialog. Programs receive EOF on stdin;
interactive programs belong in the terminal. Executable rows have a `--help`
button that delegates usage text to the program. Captured jobs have a 30-second
time limit and a 1 MiB combined output limit.

A non-executable `.js` file is an ES module running in the isolated interface:

```js
// command: toggle-terminal
export default api => api.run('toggle-terminal');
```

The optional `// command:` line labels the action. `// when: files`,
`// when: terminal`, or `// when: editor` limits it to the file list, terminal, or editor; omission
means any focus. The API includes the existing plugin API (`run`, `notice`,
`refresh`, command/event registration and interface helpers), plus `active`,
`newTab`, and `openFile`. Desktop key modules also receive `keyContext`, the
focus at dispatch (`files`, `terminal`, `editor`, or an empty string). Modules are loaded through a blob URL; relative
imports beside the source file are not resolved. There is no Node integration
in the renderer. Native work belongs in an executable or the existing explicit
bridge operations.

A non-executable empty file disables an inherited combination and lets the
focused control handle it. A non-executable `.sh` or `.py` is identified as
unsupported by the JavaScript host; making it executable with a shebang gives
it an interpreter. The suffix never outranks executable permission.

Within one layer, executables outrank importables, and extensionless files
outrank suffixed importables. Thus a new `ctrl/b` program replaces the copied
`ctrl/b.js` default. Remaining ties resolve in sorted filename order, with the
later file winning and a warning in the dialog. Removing a
user file reveals the inherited binding. Empty files mask it. The GUI refuses
to replace hand-written modules, executables, or symlinks; **Open source** is
the editing route for those files.

## Inspect, search, edit

**F12**, **Alt+?**, and **Ctrl+Alt+Shift+K** open Keyboard bindings when the
host delivers those chords. Press `?` while browsing Files or reading.
Shaddai keeps `?` available in Files and reserves it for input in the editor
and terminal. Normal mode records the actual
combination and shows its current action and source. Escape stops recording;
a second Escape can close the dialog. The binding editor can choose an app
command, disable the combination, or reveal its inherited definition. It
writes the same directives you can enter with any text editor:

```sh
# yhwh-key ctrl/alt/k hotkeys
# yhwh-key alt/d location files
# yhwh-key ctrl/shift/b off
```

The optional last word limits a shortcut to `files`, `editor`, or `terminal`.
`off` removes the app binding for the chord. Delete the directive or choose
**Use inherited binding** to reveal the lower layers. Each interface can run
the commands it provides. On Android and iOS, edit `/.bshrc` at the workspace root.

Advanced mode searches text, wildcards, or regular expressions. `ctrl`,
`ctrl/*/k`, and `/ctrl.*shift/` are examples. Invalid expressions produce a
visible message. Typing a shell command does not execute it; **Run shell** or
submitting the form runs it with the current effective list on stdin:

```sh
grep ctrl | grep -v alt
awk -F '\t' '$2 == "exec"'
```

`cd ctrl/alt` and `cd alt/ctrl` enter the same virtual modifier namespace.
`ls` shows all effective binding files involving those modifiers, including
bindings with additional modifiers. `pwd`, `cd /`, `cd ..`, and `cd ./shift`
support browsing. A bare modifier path is root-relative in this virtual view.
Other commands run in the tab's real working directory with the namespace's
list on stdin. The virtual namespace is a view; it is not a FUSE mount.

The same list is available outside the GUI:

```sh
yhwh keys list | grep ctrl | grep -v alt
yhwh keys paths
yhwh keys cd alt/ctrl /path/to/directory
find ~/.config/yhwh/etc/keys -type f
```

The list has one tab-separated line per effective combination, including
disabled entries: combination, kind, command, focus, source filename. The
files and this reusable conversion are the configuration.

## Prefix shell configuration

Every prefix can contain `etc/profile`, a normal Bash source file. It runs
before the scoped `rc` and Three's visual settings. In `~/.bshrc`, `yhwh_`
assignments set initial app values, and `# yhwh-key` directives bind actions.
The app reads assignments in a noninteractive Bash with `YHWH_CONFIG_ONLY=1`.
Prefix and directory settings can refine those defaults. Profile variables can
configure the layout.

```sh
export yhwh_keys_directory=etc/keys
export yhwh_bashrc_file=etc/bashrc
export yhwh_completions_directory=lib/bash/completions
export yhwh_terminal_font_size=16
```

The effective layout variables select those paths beneath each active prefix.
Profiles execute with `YHWH_PREFIX` set to their prefix; legacy relative asset
paths retain their previous base-directory behavior. `etc/profile` and legacy
rc files follow the existing owner/permissions rules for shell configuration.
On Unix, desktop and Shaddai start Bash by default. New tabs source
`~/.bashrc`, then `~/.bshrc`, then prefix profiles, prefix bashrc files, and
completion files in hierarchy order. If `.bshrc` used to source `.bashrc`, remove
the duplicate source line. `YHWH_NO_SHELL_RC=1` skips both home files.
Set `yhwh_home_rc=no` in the launch environment or a prefix profile to skip
the host rc while keeping `.bshrc`. `YHWH_SHELL` selects a different shell.
Windows defaults to PowerShell. The Initial lists active aliases, shell functions,
builtins and executable programs on PATH.
Bash-specific prefix completions are loaded only in Bash.

**Manage ~/.bshrc** in the command palette and the Initial’s **--prefix** menu
installs and refreshes the managed shell setup. It adds the launcher and user
prefix to PATH, registers Bash or Zsh completion, and offers `getat` and
`setat`. **Connect shell startup** adds a guarded source line. To connect it
by hand, put this line anywhere in `~/.bashrc` or `~/.zshrc`:

```sh
. "$HOME/.bshrc"
```

`yhwh rc --bshrc-only` installs the block from the command line. User commands
and keyboard directives outside the block are preserved.

The desktop Settings editor and Shaddai’s shared settings write ordinary shell
assignments under the app configuration directory in `etc/settings.d`. The global
file is `rc` (`rc.three` for Three). A scope such as `/home/abe` has its own file at
`etc/settings.d/@home/@abe/rc`. Specific scopes override broader ones. Later
assignments at the same scope override earlier assignments and the equivalent
legacy `rc` section. Existing legacy files remain readable and editable.

To source a file on each successful `cd`, set `yhwh_cd_rc=.yhwh/etc/cd` in
your shell profile. Relative paths are resolved in the new working directory.
The sourced file receives the new and previous directories as `$1` and
`$2`, and can change the live shell environment. Enable this for directories
whose shell files you trust. The existing `yhwh_cd` function runs afterward.

## Default changes and platform boundaries

Ctrl+Shift+B maximizes the terminal vertically within the main area while
leaving the file manager's visibility unchanged. Ctrl+E reaches the terminal's
readline editing; it is no longer an app shortcut. Ctrl+Shift+E toggles files.

Ctrl+T opens an app tab; Ctrl+W closes it; Ctrl+Shift+T restores closed directory/file
tabs in reverse closing order. Ctrl+Tab / Ctrl+Shift+Tab and Ctrl+PageDown /
Ctrl+PageUp cycle app tabs from every pane, including the terminal.
Ctrl+Shift+backtick toggles the terminal, just like Ctrl+backtick. Each app
tab has one shell; exiting it hides the panel, and reopening starts a fresh
shell. Ctrl+Shift+W remains Quit.
Ctrl+1 and Ctrl+2 select icon and list view inside graphical Files. Outside the
pane, Ctrl+1–8 select app tab positions. Ctrl+9 selects the last tab.
Ctrl+Shift+PageUp / PageDown move the active tab. Middle-click closes a tab;
dragging reorders it. Closing a background tab retains the active tab; closing
the final tab returns to the welcome screen after the normal unsaved-file check.
Reopening starts a new shell, since the closed shell process has exited.
Alt+1/2/3 focus Files, the document, or the terminal. Ctrl+F6 and
Ctrl+Shift+F6 cycle the enabled panes. F6 and Alt+Enter maximize or restore
the pane with focus. Ctrl+Shift+Arrow and Alt+Shift+Arrow resize panels. In
Files, Ctrl+L edits the location even with a terminal open. Alt+Left/Right
traverse folder history, Alt+Up visits the parent, Alt+Home visits home, and
Ctrl+Shift+N creates a folder. In mail, Alt+Left returns one level from a
letter, catalog, or inbox. The Ctrl+Alt+1/2/3 pane shortcuts also work. Linux Ctrl bindings are literal; a `meta` file
can define a separate Command binding on macOS.

Desktop, Three, and mobile keep a keyboard PATH per tab. App-wide bindings
still apply throughout the workspace. Pane shortcuts try the focused pane first
and then the visible panes in order of recent use. Opening an image, video,
or PDF puts that viewer first. Closing a pane restores focus from the PATH.
Closing the active tab returns to the most recently used open tab. Text fields,
the terminal, and modal dialogs retain their normal input behavior.

Android and iOS share key capture, search, bundled defaults and tab behavior
when their hardware keyboard delivers the combination. Shell pipelines and
arbitrary executable bindings require desktop process APIs. Closing the last
mobile tab leaves a usable blank tab. Shaddai reads the same prefix overrides,
executes programs, and resolves simple command references against its action
list. Alt+1/2/3 focus Files, Editor, or Terminal even from the editor or shell.
Ctrl+F6 and Ctrl+Shift+F6 cycle forward and backward when the terminal reports
those chords. F6 and Alt+Enter maximize or restore the focused pane. In Files,
Alt+Left and Alt+Right move through history, Alt+Up goes to the parent, and
Ctrl+L opens the location field. Alt+Left also returns from a letter to Inbox.
Some outer terminals cannot distinguish Ctrl+Shift or Ctrl+Tab sequences,
and browser DOM modules require the desktop. Obsidian's Navigator supports
Alt+Left/Right for folder history, Alt+Up for the parent, and Alt+Home for the
vault root. Open **YHWH: Keyboard bindings** or press F12 or Alt+? to capture
a chord for a supported YHWH action. Linux and macOS use `yhwh` on PATH to
edit `~/.bshrc`. Mobile Obsidian writes `.bshrc` at the vault root. Use
Obsidian's Hotkeys settings for other Obsidian commands. The common `yhwh keys`
command makes the desktop binding list available to terminal tooling.
