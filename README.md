# YHWH

> Run programs from `bin/`. Edit defaults in `etc/`.
> Shell and terminal support lives in `lib/`, shared assets in `share/`, and app implementation in `src/`.

```sh
export PATH="$PWD/bin:$PATH"
yhwh --help
make help
```

`make` opens YHWH and `make tty` opens Shaddai. `make install` copies
commands, libraries, configuration, and manuals into `$PREFIX/bin`,
`$PREFIX/lib`, `$PREFIX/etc`, and `$PREFIX/usr/share/man`.
`make develop` links those files to the checkout, and `make uninstall`
removes the files recorded by the installer. Set `PREFIX` in the environment
or export it in `~/.bshrc`. The default is `~/.global`.

Run `yhwh prefix --json` or open **Settings → Advanced → Shell & installation**
to see the resolved paths. App diagnostics append to `$PREFIX/var/log/yhwh`.

`make world-develop` and `make world-install` install the dedicated `~/world`
and `~/world/mnt/sinai` layouts, respectively, and register their desktop
launchers. Remove them with `make world-uninstall`. `make package` writes
the standalone archive under `var/tmp/yhwh/packages/`.

## The Unix shell

With `yhwh-unix` on PATH, run `yhwh --unix shell` to open its shell.
Set `YHWH_UNIX` to select another executable. On the Unix desktop, live
conversation can use the same executable through its relay command.

The ix ports tree can run `make install PORT_INSTALL=1 PREFIX=/path/to/prefix`
to place the app in a dedicated prefix and add `yhwh-el` to its bin directory.
Use `IX_HOME=/path/to/root` to run `make world` and `make chroot` from that tree.

## Install with pip

Use Python 3.11 or newer on a Unix host. The wheel includes Shaddai,
the desktop and Sinammon interfaces, the prebuilt Obsidian plugin, and YHWH's
shell configuration and completion files.

```sh
pip install yhwh
shaddai
yhwh --help
```

The desktop and YHWH command-line tools use Node.js 24.15+ or
22.22.2+ on their respective LTS lines. Use your system's Node.js, or install
`yhwh[node]` if your platform is supported. [Supported Node.js wheels](https://github.com/njzjz/nodejs-wheel#available-builds)

Run `yhwh-runtime` once to install the locked Electron and PTY dependencies
in your cache, then run `yhwh open default` or `yhwh open three`. The setup
uses npm and may need a C++ toolchain. On NixOS it uses the host's Electron.
Set `YHWH_ELECTRON` or put Electron on `PATH` to use a particular host build.

Sinammon uses the prebuilt UI with the host's Cinnamon CJS, GTK 3 and
WebKitGTK 4.1. Run `sinammon --check-runtime` to check that stack.
Use `yhwh-obsidian install VAULT` for an Obsidian vault. The wheel includes
the mobile web build. Android and iOS installations use their respective
native app packages.

For a local release, use an environment with `build` and `twine` installed.
`make pypi` builds and checks the wheel and source archive in `dist/`, using
the version from `src/package.json`. `make push-test` and `make push-prod`
upload those artifacts with Twine. `make pull-test` installs the matching
TestPyPI wheel and `make pull-prod` installs from PyPI.
