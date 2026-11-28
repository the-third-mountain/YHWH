# Interface

- Start with readable files and an editor, no vault or required narrative. Interface/editor/terminal default to 16/18/15px and remain configurable.
- The quiet grey “Need Some Help?” button opens the God and Man views of the desktop’s mounted sources. The mobile equivalent opens Files and backups.
- Settings use categories, switches, sliders, and bounded numbers; rc remains the advanced escape hatch. Preserve directory scope and handwritten rc.
- A single click opens a file or unfolds and selects a folder in place. A second consecutive click or Enter enters the folder. The chevron toggles expansion, and modified clicks select rows. Ctrl+1 and Ctrl+2 switch between icon and list view inside Files. Keep filters, scroll positions, and views per tab.
- Ctrl+L clears the visible terminal from any pane. With the terminal hidden, it focuses the file location field. Explicit terminal actions focus the terminal when they reveal it.
- A shell launch inherits the caller’s directory. Launchers use **Settings → Files & editor → Default directory**. Desktop defaults to the user’s home. Mobile defaults to its storage root.
- Ctrl+Up/Down steps the terminal between hidden, split and vertically maximized. Ctrl+Right/Left does the same for the file manager. Add Shift to move the divider in smaller steps. Hold the shortcut to repeat it. For unchanged defaults, adding Alt still works. **Settings → Keys** edits each shortcut and the resize step, with pixels on desktop and rows or columns in Shaddai.
- Use clear tool labels and restrained Unix-style marks, not decorative platform symbols. Keep the first screen quiet.
- The document pane uses Everforest and Noto typography. Markdown Live Preview, Source, and Reading share the six colors from `.obsidian/snippets/ld.css` in dark mode. Light mode uses deeper shades of the same hues for contrast. Markdown notes honor `font-serif`, `font-mono` (or `monospace`), and `large-text` in the frontmatter `cssclasses` field. Reading hides properties, preserves paragraph indentation, and centers images. The image classes `w50`, `w75`, and `w100` set their width.

- Desktop windows start as normal windows; do not force fullscreen or maximization. Autosave starts enabled, remains configurable, and preserves explicit Save/Save as.
- Markdown opens in Live Preview. Inline syntax becomes visible at the cursor and the document remains a single editable CodeMirror buffer. Ctrl/Alt+E toggles Source and Ctrl/Alt+R toggles Reading. Keep cursor, selection, undo and saved Markdown across all three modes. Click a link to edit it in Live Preview, Ctrl/Cmd+click or use Open link at cursor to follow it, and click directly in Reading.
- Background saves serialize per buffer, preserve the original newline, and flush when leaving the app or before replacing/closing documents without prompting on normal autosave. Pause on concurrent edits or errors. Never force an autosave over a changed or removed file.
- Each app tab owns at most one PTY. Ctrl+Shift+backtick and Ctrl+backtick toggle the terminal. Ctrl+Tab and Ctrl+PageUp/Down switch app tabs. Shell CLI opens route to the owning tab. The terminal header can switch to the Initial and back while the PTY keeps running.
- The workspace opens images, videos, and PDFs in read-only viewers. PDF rows use Settings → Files & editor → Open PDFs, with Preview here as the default. Ctrl+click or double-click opens PDFs externally on desktop. The viewer toolbar can open any previewed file in the system app. Audio, spreadsheets, and CSV/TSV use the system opener directly. External opens preserve the current buffer and report launch failures.
- Trash actions await context-menu closure before opening confirmation, retain recoverability, and never fall back to permanent deletion. Provide full and relative path-copy actions.

## Directory shortcuts and folder actions

The location field shows `.` (the working directory). Below it, `~` visits
home, `@` visits the tab’s current prefix, and `/` visits the root. Their
directory names appear in muted text beneath the symbols. Press `@` while
browsing to return to the active tab’s current prefix. It remains a printable
character in editors, text fields, and terminals. Path labels and
tooltips use `~` and `@` wherever they apply. A guest’s `~` uses `/root` inside the guest. The God view uses
YHWH’s `/home/yhwh`. A folder view whose home is outside its root uses the
view’s root as home. The Obsidian navigator uses the vault root as home.

The **…** menu assigns the selected folder, or the current folder when none
is selected. `cd` updates only `.`. Setting `@` preserves `.` and `/`. A new
tab starts with `@` set to its opening directory. The `/` setter opens the
universe mode picker for the selected directory.

`cwat` prints `@`; `cwat DIRECTORY` sets it. `cd @` and `cd @/subdir`
work in the tab shell and the Initial. The location field uses the same
syntax. `@-get` and `@-set [DIRECTORY]` remain available. The **Confirm
cwat** setting applies to interactive navigation and assignments.

Add menu items under `${YHWH_CONFIG_HOME:-${XDG_CONFIG_HOME:-$HOME/.config}/yhwh}/etc/folder-menu`.
A UTF-8 `.txt` file adds an item named after the file and displays its contents.
The bundled **Hello world** is one such file. Desktop also runs executable
files with the clicked folder as both the working directory and the first
argument. For example, save this as `Show folder` and run `chmod +x 'Show folder'`.

```sh
#!/bin/sh
printf '%s\n' "$1"
```

Reopen the menu to pick up changes. Android and iOS read `.txt` actions from
`/.yhwh/etc/folder-menu` under the app storage root.

## Universes

Use **un** in Files to create or enter a universe, open it as `/`, see
templates, or open a provider. **new** defaults to an ordinary empty directory.
**cd** enters any directory and sets `@`. **go** opens a separate tab rooted
there. With no folder selected, use the current directory. The bundled
**Empty** and **Lord workshop** templates still create their historical
`.@` files and work offline.

On desktop, the ordinary directory template calls `un nu` using `un` from
PATH. When no executable is found, YHWH clones the configured Lord repository
into its user cache. **Settings → Advanced → Lord repository** sets the fallback
source. `YHWH_LORD_IS` takes precedence and the default is
`https://github.com/thedynamiclinker/lord`. The fallback runs on Unix hosts with
Git and Python 3. Windows uses a native `un` on PATH when available and otherwise creates the directory locally. Android and iOS create ordinary directories in app storage.

Export `UNPATH` in `~/.bshrc` to find provider directories. Export `UNROOT` if
each provider should follow the current directory relative to a common
root. In **Files → un → Providers**, open a provider at `...` or preview
files available to bring down. In the tab shell, type `dn`, `up`, `o`, or
`@ cat FILE`. These actions use Lord’s provider protocol and the live shell
environment.

```sh
yhwh un ls
yhwh un new work
un cd work
yhwh un new workshop --template workshop
un cd workshop
yhwh un new ../alpine --template alpine
yhwh un new ../from-docker-hub --from docker.io/library/alpine:latest
yhwh un go ../alpine --mount "$PWD" --mount-rw "$HOME/scratch" --sudo
yhwh un go ../alpine --native
```

On Linux, OCI imports use **Skopeo** and **umoci**. They download and unpack a
root filesystem for the host architecture without starting the image's
entrypoint. Specify a tag or SHA-256 digest to select an image version. The
Alpine, Nix, Gentoo and Arch choices add lord commands from `$YHWH_LORD_DIR/bin`,
`~/src/lord/bin`, or the directory containing `lord` on PATH. The Debian YHWH
choice includes Node and adds the YHWH CLI and its prefix files. Guest
interpreters and model providers follow the guest's own installation and login
setup. `lord` uses Bash, and `un` uses Python 3.

**Folder view** uses a directory as `/` for the app’s file navigation. It
works for ordinary directories, including the Android and iOS app workspace. A desktop terminal in a folder tab is an
ordinary host shell. The Initial’s `chroot DIRECTORY` sets the folder root in
the current tab and `chroot --leave` returns to the previous directory.

The Linux guest mode uses **Bubblewrap** and runs `/bin/sh` by default. It accepts an accessible Linux root directory. Use `-- /absolute/command`
to run another guest command. Outer paths appear by basename under `/mnt/host`.
Use `--mount` for read-only access and `--mount-rw` to let the guest change a
host file or directory. Relative paths resolve from the outer working directory.
Mounts belong to the session. Use `--network` to share host networking.
`--sudo` permits a retry after an unprivileged namespace failure. This route
requires system-installed Bubblewrap, util-linux `unshare` and sudo. The guest
root identity maps to the invoking user, and sudo authenticates on the terminal.
Imported shell settings are available inside the guest. The host skips imported
directory prefixes.

**System chroot (sudo)** or `--native` calls Linux’s system `chroot`, using sudo
for an unprivileged caller. It requires a runnable guest shell and executes
guest code as root. Use a root filesystem you trust. Mounts and networking
use the host’s existing setup. The native terminal has its own working directory
and accepts direct terminal input.

The Man and God file views open the checkout’s `mnt/roots` and `mnt/sinai`
with shared files from `mnt/we`. These directories can be browsed before they
have a Linux shell. The separately built system from `make world` lives at
`/mnt/sinai`.

Shaddai offers `un` in Files and Commands. Its `:` prompt accepts the same
commands and passes other input to the running shell. The Obsidian plugin uses
its vault for offline starters.
On Linux it delegates OCI imports and the Go dialog to the installed `yhwh`
command. Company and THWH open the shared desktop workflow from **File →
Universes**. Android and iOS create and browse offline starter directories
inside the app workspace. OCI import and guest process execution require the Linux host.

The shell runs `up` and `dn` from PATH with ordinary arguments and streams.
`yhwh un` passes recipe subcommands through to the installed `un`.

## Editing keys

Use Ctrl on Linux and Windows or Cmd on macOS for editor formatting and search.
**Ctrl+B** and **Ctrl+I** toggle bold or italic in Markdown. **Ctrl+K** inserts a
Markdown link, **Ctrl+Shift+C** inserts a fenced code block, and
**Ctrl+Shift+Q** toggles a blockquote. **Alt+Up/Down** moves the selected lines
and **Alt+Shift+Up/Down** duplicates them. **Tab** and **Shift+Tab** indent and
outdent. **Ctrl+F** searches the active buffer. Click a Markdown task checkbox
in Live Preview to update the source. **Ctrl+B** keeps its terminal shortcut
outside the Markdown editor, and **Ctrl+backtick** opens the terminal from the editor.

## Syntax highlighting

The lower-right picker shows **Auto** and the language it found. Desktop uses
`xdg-mime`, with `file --mime-type` as a fallback. Both desktop and mobile use
known filenames and extensions, executable shebangs, and recognizable HTML,
XML, or JSON for files with generic types. Pick any listed language to override
highlighting in the open buffer. Use **Plain Text** to turn it off.

After choosing a language, open **Why?** to save an explanation locally. Use
the same form to make a language the Auto choice for a filename, extension,
or extension under the file's folder. The explanation is a record for review.
Auto applies explicit rules.

YHWH looks for `etc/editor/languages` under the system, user, and ancestor
`.yhwh` prefixes, in that order. The settings form writes to the user prefix,
normally `~/.config/yhwh` or `$YHWH_CONFIG_HOME`. Rules are UTF-8, one per line,
with tab-separated fields. Blank lines and comments beginning with `#` are
ignored. The last matching rule wins. A fourth field optionally limits a rule
to files under that absolute directory. Old `file_types` settings still work
and are applied before the flat rules.

```text
filename	notes	markdown
extension	logconf	properties files
extension	conf	nginx	/home/abe/sites
mime	text/x-tex	latex
```

Explanations go to `var/lib/editor/language-feedback.tsv` under the same user
prefix. Each row contains the UTC timestamp, path, MIME type, Auto language,
chosen language, and explanation. The rule and feedback files escape literal
backslashes, tabs, CR, and LF as `\\`, `\t`, `\r`, and `\n`.
Android and iOS store the same files in the app's private Library.

## Editing keys

Use Ctrl on Linux and Windows or Cmd on macOS for editor formatting and search.
**Ctrl+B** and **Ctrl+I** toggle bold or italic in Markdown. **Ctrl+K** inserts a
Markdown link, **Ctrl+Shift+C** inserts a fenced code block, and
**Ctrl+Shift+Q** toggles a blockquote. **Alt+Up/Down** moves the selected lines
and **Alt+Shift+Up/Down** duplicates them. **Tab** and **Shift+Tab** indent and
outdent. **Ctrl+F** searches the active buffer. Click a Markdown task checkbox
in Live Preview to update the source. **Ctrl+B** keeps its terminal shortcut
outside the Markdown editor, and **Ctrl+backtick** opens the terminal from the editor.

## Syntax highlighting

The lower-right picker shows **Auto** and the language it found. Desktop uses
`xdg-mime`, with `file --mime-type` as a fallback. Both desktop and mobile use
known filenames and extensions, executable shebangs, and recognizable HTML,
XML, or JSON for files with generic types. Pick any listed language to override
highlighting in the open buffer. Use **Plain Text** to turn it off.

After choosing a language, open **Why?** to save an explanation locally. Use
the same form to make a language the Auto choice for a filename, extension,
or extension under the file's folder. The explanation is a record for review.
Auto applies explicit rules.

YHWH looks for `etc/editor/languages` under the system, user, and ancestor
`.yhwh` prefixes, in that order. The settings form writes to the user prefix,
normally `~/.config/yhwh` or `$YHWH_CONFIG_HOME`. Rules are UTF-8, one per line,
with tab-separated fields. Blank lines and comments beginning with `#` are
ignored. The last matching rule wins. A fourth field optionally limits a rule
to files under that absolute directory. Old `file_types` settings still work
and are applied before the flat rules.

```text
filename	notes	markdown
extension	logconf	properties files
extension	conf	nginx	/home/abe/sites
mime	text/x-tex	latex
```

Explanations go to `var/lib/editor/language-feedback.tsv` under the same user
prefix. Each row contains the UTC timestamp, path, MIME type, Auto language,
chosen language, and explanation. The rule and feedback files escape literal
backslashes, tabs, CR, and LF as `\\`, `\t`, `\r`, and `\n`.
Android and iOS store the same files in the app's private Library.
