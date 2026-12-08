"""Read and update the shared YHWH rc file."""

import argparse
import os
from pathlib import Path
import re
import shlex
import tempfile


DEFAULT_INTERFACE = "el"
INTERFACE_SETTING = re.compile(r"^\s+(?:export\s+)?yhwh_default_interface=([^\r\n]*)$")


def default_prefix():
    return Path.home() / ".global"


def user_rc():
    return Path.home() / ".rc"


def ensure_user_rc():
    """Place settings under the default prefix and link the home rc there."""
    rc = user_rc()
    target = default_prefix() / "etc" / "rc"
    target.parent.mkdir(parents=True, exist_ok=True)
    linked = rc.is_symlink() and Path(os.path.abspath(rc.parent / os.readlink(rc))) == target
    if rc.exists() and not rc.is_file():
        raise ValueError(f"{rc} must be a file or a symlink to {target}.")
    if rc.is_symlink() and not linked and not rc.exists():
        raise ValueError(f"{rc} is a broken symlink. Check its destination before relinking it to {target}.")
    if not target.exists():
        home = rc.parent
        legacy = Path(os.environ.get("YHWH_CONFIG_HOME") or
                      Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "yhwh") / "rc"
        source = rc if rc.exists() else legacy
        if target.is_symlink():
            raise ValueError(f"{target} is a broken symlink. Check its destination before writing settings.")
        with tempfile.NamedTemporaryFile(dir=target.parent) as staged:
            if source.is_file():
                origin = os.fsencode(source.parent.absolute())
                if source == legacy and b"\r" not in origin and b"\n" not in origin:
                    staged.write(b"# yhwh-origin: " + origin + b"\n")
                staged.write(source.read_bytes())
                staged.flush()
            try:
                os.link(staged.name, target)
            except FileExistsError:
                pass
    if not target.is_file():
        raise ValueError(f"{target} must be a configuration file.")
    if linked:
        return rc
    if rc.exists():
        if rc.read_bytes() != target.read_bytes():
            raise ValueError(f"{rc} and {target} contain different settings. Combine them before relinking {rc}.")
        with tempfile.TemporaryDirectory(dir=rc.parent) as directory:
            link = Path(directory) / "rc"
            link.symlink_to(target)
            link.replace(rc)
    else:
        try:
            rc.symlink_to(target)
        except FileExistsError:
            if not rc.is_symlink() or Path(os.path.abspath(rc.parent / os.readlink(rc))) != target:
                raise
    return rc


def configured_interface():
    try:
        text = user_rc().read_text(encoding="utf-8", errors="surrogateescape")
    except FileNotFoundError:
        return None
    value = None
    scope = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            scope = line.strip()
        elif scope == "/" and (match := INTERFACE_SETTING.fullmatch(line)):
            assignment = match[1]
            try:
                words = shlex.split(assignment, comments=True)
            except ValueError:
                continue
            if len(words) <= 1:
                value = words[0] if words else None
    return value or None


def config(args, interfaces, aliases):
    parser = argparse.ArgumentParser(prog="yhwh config", description="Read or update the default interface in ~/.rc.")
    parser.add_argument("setting", nargs="?", choices=("default-interface",))
    parser.add_argument("interface", nargs="?", metavar="INTERFACE")
    parser.add_argument("--unset", action="store_true", help="Restore the default interface for yhwh open")
    options = parser.parse_args(args)
    if options.unset and (not options.setting or options.interface):
        parser.error("use 'yhwh config default-interface --unset' to restore the default")
    selected = aliases.get(options.interface, options.interface)
    if selected and selected not in interfaces:
        parser.error(f"unknown native interface: {options.interface}")
    rc = ensure_user_rc()
    current = configured_interface()
    if (options.unset or selected) and selected != current:
        with rc.open("a") as stream:
            stream.write(f"\n/\n    yhwh_default_interface={shlex.quote(selected or '')}\n")
        current = selected
    print(current or DEFAULT_INTERFACE)
    return 0
