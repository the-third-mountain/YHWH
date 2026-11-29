# Shaddai

Open a directory or file in a terminal workspace with a file browser, editor,
shell, and media playback. Press F1 for Help & keys or Alt+P for commands.
Alt+1, Alt+2, and Alt+3 focus Files, Editor, and Terminal. Alt+arrows or
Alt+`h/j/k/l` move between panes. See the [workspace guide](../../doc/tty.md)
for more shortcuts.

From the repository root, use `make tty-build`, `make tty-check`, or
`make tty OPEN=PATH`. From the Shaddai directory, use:

```sh
make deps
make check
make run ARGS=~/obsidian/YHWH
```

Shaddai uses Python 3.11 or newer. `make deps` installs the Python package and
its dependencies in `.venv`. `make develop` installs them in the active Python
environment. Both are editable installs that use the code in this checkout.

`pip install .` installs `shaddai`, `shaddai-fonts`, `el-shaddai` and
`yhwh-tty` in the active Python environment. With `yhwh-tty` on `PATH`,
`yhwh tty [PATH]` opens Shaddai through YHWH's external command dispatch.
`make install PREFIX="$HOME/.local"` copies the launchers into `bin/`,
the Python code into `lib/shaddai/`, the defaults into `etc/`, and the C console diagnostic into
`libexec/`. Make supports `DESTDIR` for staging. Put a `python3` with
`prompt_toolkit`, `pyte`, and `Pygments` on `PATH`, or point `SHADDAI_PYTHON`
at one, such as the `.venv/bin/python` created by `make deps`.

Font changes on a Linux virtual console use `setfont` from kbd. Shaddai reads
YHWH profiles and keys from its shared prefixes. Shaddai-specific settings
live in `~/.config/shaddai/etc/config.toml` by default. Use **Configuration
paths** in Settings to see which paths the workspace reads.

## Images and video

Press Enter on an image or video in Files, use `:open PATH`, or launch
`shaddai PATH` directly. Opening a video installs `mpv` if needed, then plays it
in the same terminal. Shaddai supports apt, pacman, dnf, zypper, apk, Homebrew,
and Nix. Follow any package manager prompts in the terminal. Nix installs into
the Shaddai prefix at `var/mpv-profile`. On other hosts, put an `mpv` build with
terminal video output on `PATH`. Images use an available `mpv`.

A Linux virtual console uses colored character cells. Kitty and Ghostty can
display pixels when mpv supports their graphics protocol.

Press **Space** to pause or resume video and **Left** or **Right** to seek. Press
**q** to return to the workspace. A still image stays open until you close it.

## Editor keys

Open **Settings → Files and editor → Editor keys** to select Vim, Emacs or
Nano. The default, **auto**, reads `$EDITOR` and recognizes paths and
arguments such as `nvim -f` or `emacsclient -t`. An unset or unrecognized
editor uses the usual Shaddai bindings.

Vim uses modal editing and supports `:w`, `:q` and `:wq`. Emacs uses its
line-editing keys and Ctrl+X Ctrl+S to save.
Nano adds Write Out (Ctrl+O), Where Is (Ctrl+W), Close (Ctrl+X), Cut Line
(Ctrl+K), Paste (Ctrl+U), Undo (Alt+U) and Redo (Alt+E). F1 opens Help & keys
from every editor mode.

## PyPI releases

`make dist` builds the wheel and source archive in `dist/`. Upload them with
`make push-test` for TestPyPI or `make push-prod` for PyPI. Both use Twine's
credentials for the selected repository.

Run `make pull-test` or `make pull-prod` in a fresh virtual environment to try
the published package. `make pull-test` fetches the wheel from TestPyPI and
installs its dependencies from pip's usual index.
