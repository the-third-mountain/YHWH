# YHWH

YHWH — Toward a pro-human AI apocalypse.

```sh
pip install yhwh
yhwh
yhwh shaddai
yhwh three
```

Use Python 3.11 or later on Unix. The Python package installs El, Shaddai, and
Three. El and Three use Electron, Node.js, and npm. Shaddai uses Linux terminal
and console facilities. Each launcher reports the host dependencies it needs.

`yhwh` opens El by default. `yhwh NAME ARGS` runs the first executable
`yhwh-NAME` on `PATH`, forwarding the arguments. Run `yhwh commands` to list the
commands available in your shell. The compatibility names `default` and
`desktop` open El, `shdi` opens Shaddai, and `tty` opens Baal.

```sh
yhwh install --list
yhwh install obsidian
yhwh obsidian install ~/Notes
yhwh help obsidian
yhwh completion
```

`yhwh install NAME` clones the interface's `yhwh-NAME` repository from
`the-third-mountain` with Git and runs its `make install`. The source stays in
`${XDG_DATA_HOME:-~/.local/share}/yhwh/src`, so running the command again can
fast-forward the same checkout and reinstall it. Set `YHWH_REPO_BASE` to a
directory of local repositories or another Git hosting base. The command uses
the active Python virtual environment as the installation prefix when available
and `~/.global` otherwise. `--prefix DIR` or `PREFIX` overrides it. Keep the
prefix's `bin` on `PATH`.

`yhwh help` opens the launcher manual. `yhwh help NAME` opens the interface's
manual when it is installed and can also run the interface's `--help`.
`yhwh completion` installs completions for Bash, Zsh, or Fish based on
`$SHELL`. Bash loads the script through bash-completion. Use
`yhwh completion --install bash` to choose a shell or
`yhwh completion --print bash` to print the script.

## Build from source

```sh
python3 -m venv .venv
. .venv/bin/activate
make develop
yhwh --help
```

`make install` installs the launcher into the selected Python environment.
`make develop` installs it in editable mode. Both use sibling El, Shaddai and
Three checkouts when all three are present. Set `LOCAL_TRINITY=0` to resolve
them from the configured Python index. `make uninstall` removes the launcher
from that environment. `make install-man` and `make uninstall-man` accept
`MANDIR` and `DESTDIR` to manage the standalone manual. `make pypi` builds and
validates the source distribution and wheel. Install the `develop` extra for
the release tools.
