# Universe

`make check` installs the tools to a temporary prefix and tries two worlds
that both supply `hello`. `make` stages the package in `dst/`.
`make install PREFIX=/absolute/prefix` installs the package and seeds missing
path files.

A world is a prefix. The `worlds` file lists worlds in search order. A
place is the directory `src/NAME` in one of those worlds.

```sh
world
universe bin/hello
universe etc/hello
name hello
place hello
place '$HOME' hello
```

`universe etc/hello` prints every match, one pathname per line. `name hello`
shows executable matches in the current `PATH`, including temporary overrides,
then adds the matching `bin`, `etc`, `lib`, `src`, and `var` entries in the
listed worlds. The caller can pick a file or read several. An empty result
exits with status 1.

## Path files

Edit `$HOME/etc/path` and `$HOME/etc/worlds` for personal settings, or
`/etc/path` and `/etc/worlds` for system settings. Set `UNIVERSE_USER_ETC` or
`UNIVERSE_SYSTEM_ETC` to read from another directory. Use one absolute path
per line. Blank lines and lines beginning with `#` are comments. References
such as `$HOME` and `${ROOT}` expand to defined environment variables.

```sh
universe path list
universe path add --user --first '$HOME/bin'
world add --user --last '$HOME/world'
```

Personal entries precede system entries. An explicit `path` file sets that
scope's command directories. With only a `worlds` file, the default is each
listed world's `bin`. Edit the file directly to put an entry between two
others.

To use the path list, add these lines to your usual shell startup file,
using your installed library's path. Keep the host's tool directories in
the system list so the shell can find its normal commands.

```sh
. /absolute/prefix/lib/sh/universe
universe_startup
```

The commands use a POSIX shell, AWK and standard Unix utilities. The path
files and lookup behavior can be implemented independently on another system.
