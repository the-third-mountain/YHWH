"""Shell completion scripts and dynamic suggestions."""

import argparse
import importlib.resources
import os
from pathlib import Path
import sys


SHELLS = ("bash", "zsh", "fish")
HELP = {"-h", "--help"}
ANDROID_FLAGS = {"--apk": "file", "--avd": "text", "--headless": None}
WNIX_FLAGS = {"--iso": "file", "--memory": "text", "--cpus": "text", "--headless": None}


def completion(args):
    parser = argparse.ArgumentParser(prog="yhwh completion", description="Install or print shell completion.")
    parser.add_argument("shell", nargs="?", choices=SHELLS)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--install", action="store_true", help="Install for the selected shell")
    mode.add_argument("--print", action="store_true", help="Print the completion script")
    options = parser.parse_args(args)
    shell = options.shell or Path(os.environ.get("SHELL") or "bash").name
    if shell not in SHELLS:
        parser.error(f"unsupported shell '{shell}'. Specify bash, zsh, or fish.")
    script = importlib.resources.files("yhwh").joinpath("completions", shell).read_text()
    if options.print or (options.shell and not options.install):
        sys.stdout.write(script)
        return 0
    home = Path.home()
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    if shell == "bash":
        path = data / "bash-completion" / "completions" / "yhwh"
    elif shell == "fish":
        path = config / "fish" / "completions" / "yhwh.fish"
    else:
        path = data / "zsh" / "site-functions" / "_yhwh"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(script)
    print(f"Installed {path}")
    if shell == "zsh":
        quoted = str(path.parent).replace("'", "'\"'\"'")
        setup = f"fpath=('{quoted}' $fpath)"
        rc = Path(os.environ.get("ZDOTDIR") or home) / ".zshrc"
        previous = rc.read_text() if rc.exists() else ""
        if setup not in previous.splitlines():
            rc.parent.mkdir(parents=True, exist_ok=True)
            with rc.open("w") as stream:
                stream.write(f"{setup}\n{previous}\nautoload -Uz compinit && compinit\n")
    return 0


def _values(names):
    return [("value", name) for name in sorted(names)]


def _options(words, flags):
    if "--" in words or HELP.intersection(words):
        return []
    pending = flags.get(words[-1]) if words else None
    if pending in {"file", "directory"}:
        return [(pending, "")]
    if pending:
        return []
    used = {word.partition("=")[0] for word in words}
    return _values((flags.keys() | HELP) - used)


def _delegate(args, commands):
    if "el" in commands:
        executable = str(commands["el"])
        os.execv(executable, [executable, "--workspace-cli", "_complete", *args])


def _open(words, commands, apps, aliases, android):
    if not words:
        names = (apps.keys() | commands.keys() | aliases | android | {"android", "wnix", "os"}) - {"eve"}
        return _values(names | HELP) + [("file", "")]
    target, *rest = words
    if target in HELP or target == "eve":
        return []
    if target == "android":
        if not rest:
            return _values(android) + _options([], ANDROID_FLAGS)
        if rest[0] in android:
            rest = rest[1:]
        return _options(rest, ANDROID_FLAGS)
    if target in android:
        return _options(rest, ANDROID_FLAGS)
    if target in {"wnix", "os"}:
        return _options(rest, WNIX_FLAGS)
    if target == "--":
        return [] if rest else [("file", "")]
    if target not in commands or target in apps or target in aliases:
        _delegate(["--shell", "open", *words], commands)
    return [] if HELP.intersection(rest) else _values(HELP) + [("file", "")]


def complete(args, commands, apps, builtins, aliases, legacy, *, android=()):
    if not args or args[0] != "--shell":
        _delegate(args, commands)
        return 0
    words = args[1:]
    open_aliases = {name for name, target in aliases.items() if target in apps or target in commands}
    names = apps.keys() | commands.keys() | builtins | open_aliases
    if "el" in commands:
        names |= legacy
    if not words:
        for value in sorted(names | HELP | {"--version", "--unix"}):
            print(f"value\t{value}")
        return 0
    command, *rest = words
    android = set(android)
    if command == "install":
        suggestions = _options(rest, {"--prefix": "directory", "--list": None})
        if rest[-1:] != ["--prefix"] and not HELP.intersection(rest) and "--list" not in rest:
            selected = {aliases.get(name, name) for name in rest}
            choices = apps.keys() | {name for name, target in aliases.items() if target in apps}
            if "--" in rest:
                choices = apps.keys()
            suggestions += _values({name for name in choices if aliases.get(name, name) not in selected})
    elif command == "help":
        suggestions = _values(names | HELP | {"yhwh", "dict", "nsh"}) if not rest else []
    elif command == "completion":
        flags = {} if {"--install", "--print"}.intersection(rest) else {"--install": None, "--print": None}
        suggestions = _options(rest, flags)
        if not set(SHELLS).intersection(rest) and not HELP.intersection(rest):
            suggestions += _values(SHELLS)
    elif command == "commands":
        suggestions = _values({"--help"}) if not rest else []
    elif command == "open":
        suggestions = _open(rest, commands, apps, open_aliases, android)
    elif command == "os":
        if rest[:1] == ["open"]:
            suggestions = _options(rest[1:], WNIX_FLAGS)
        else:
            suggestions = _values(HELP | {"gui", "minimal", "both", "open"}) if not rest else []
    elif command in android:
        suggestions = _values(HELP | {"--device"}) if not rest else []
    elif command == "eve":
        suggestions = _values(HELP | {"--simulator"}) if not rest else []
    elif command in names or command.removesuffix(":") in legacy:
        _delegate(args, commands)
        suggestions = _values(HELP) + [("file", "")] if command in commands and not HELP.intersection(rest) else []
    else:
        suggestions = []
    for kind, value in suggestions:
        print(f"{kind}\t{value}")
    return 0
