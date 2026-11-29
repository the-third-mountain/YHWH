# YHWH

> Run programs from `bin/`. Edit defaults in `etc/`.
> Shell and terminal support lives in `lib/`, shared assets in `share/`, and app implementation in `src/`.

```sh
export PATH="$PWD/bin:$PATH"
yhwh --help
make help
```

`make` opens YHWH. `make tty` opens Shaddai. `make develop` links the checkout into
`~/world`. `make install` copies a standalone prefix into `~/world/mnt/sinai`.
`make package` archives that layout in `var/tmp/yhwh/packages/`.
