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
BASH_STARTUP = """if [[ -r ${BASH_SOURCE[0]%/*}/../completions/yhwh ]]; then
    source "${BASH_SOURCE[0]%/*}/../completions/yhwh" --with-dirs
fi
"""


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
    if shell == "bash":
        startup = path.parent.parent / "startup" / "yhwh.bash"
        startup.parent.mkdir(parents=True, exist_ok=True)
        try:
            with startup.open("x") as stream:
                stream.write(BASH_STARTUP)
        except FileExistsError:
            pass
        else:
            print(f"Installed {startup}")
    elif shell == "zsh":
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


def _open(words, current, interfaces, aliases, android):
    if not words:
        names = interfaces | android | {"android", "wnix"}
        if current.startswith("-"):
            return _values(HELP | {"--"})
        if current and not any(name.startswith(current) for name in names):
            return [("file", "")]
        return _values(names)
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
    if aliases.get(target, target) in interfaces and not rest:
        return _values(HELP) if current.startswith("-") else [("file", "")]
    return []


def _cd(words, current):
    flags = {"-a", "--all"}
    if HELP.intersection(words):
        return []
    if "--" in words:
        last = words.index("--")
        if words[last + 1:]:
            return []
        words = words[:last]
    elif current.startswith("-"):
        return _values(HELP if flags.intersection(words) else HELP | flags | {"--"})
    if any(word not in flags for word in words):
        return []
    return [("directory", ""), ("directory-key", "")]


def complete(args, commands, apps, builtins, aliases, legacy, *, android=()):
    if not args or args[0] != "--shell":
        _delegate(args, commands)
        return 0
    words = args[1:]
    current = ""
    if words[:1] == ["--current"] and len(words) > 1:
        current, *words = words[1:]
    android = set(android)
    names = (apps.keys() | commands.keys() | builtins) - aliases.keys()
    interfaces = names - builtins - android - {"android", "eve", "os", "wnix"}
    command, *rest = words or [""]
    if not command:
        suggestions = _values(HELP | {"--version", "--unix"} if current.startswith("-") else names)
    elif command == "install":
        suggestions = _options(rest, {"--prefix": "directory", "--list": None})
        if rest[-1:] != ["--prefix"] and not HELP.intersection(rest) and "--list" not in rest:
            selected = {aliases.get(name, name) for name in rest}
            suggestions += _values(apps.keys() - selected)
    elif command == "help":
        suggestions = _values(names | HELP | {"yhwh"}) if not rest else []
    elif command == "completion":
        flags = {} if {"--install", "--print"}.intersection(rest) else {"--install": None, "--print": None}
        suggestions = _options(rest, flags)
        if not set(SHELLS).intersection(rest) and not HELP.intersection(rest):
            suggestions += _values(SHELLS)
    elif command == "commands":
        suggestions = _values({"--help"}) if not rest else []
    elif command == "config":
        suggestions = _values({"default-interface"} | HELP) if not rest else []
        if rest == ["default-interface"]:
            suggestions = _values(interfaces | {"--unset"})
    elif command == "cd":
        suggestions = _cd(rest, current)
    elif command == "open":
        suggestions = _open(rest, current, interfaces, aliases, android)
    elif command == "os":
        if rest[:1] == ["open"]:
            suggestions = _options(rest[1:], WNIX_FLAGS)
        else:
            suggestions = _values(HELP | {"gui", "minimal", "both", "open"}) if not rest else []
    elif command in android:
        suggestions = _values(HELP | {"--device"}) if not rest else []
    elif command == "eve":
        suggestions = _values(HELP | {"--simulator"}) if not rest else []
    elif aliases.get(command, command) in commands or command.removesuffix(":") in legacy:
        _delegate(["--shell", *words], commands)
        installed = aliases.get(command, command) in commands
        suggestions = _values(HELP) + [("file", "")] if installed and not HELP.intersection(rest) else []
    else:
        suggestions = []
    for kind, value in suggestions:
        print(f"{kind}\t{value}")
    return 0
