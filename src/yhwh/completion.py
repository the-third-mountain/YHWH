"""Shell completion scripts and dynamic suggestions."""

import argparse
import importlib.resources
import os
from pathlib import Path
import sys


SHELLS = ("bash", "zsh", "fish")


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


def complete(args, commands, apps, builtins, aliases, legacy):
    if not args or args[0] != "--shell":
        if "el" not in commands:
            return 0
        executable = commands["el"]
        os.execv(executable, [str(executable), "--workspace-cli", "_complete", *args])
    words = args[1:]
    names = commands.keys() | builtins | {name for name, target in aliases.items() if target in commands}
    if "el" in commands:
        names |= legacy
    if not words:
        suggestions = names
    elif words[0] == "install":
        suggestions = apps.keys() - set(words[1:]) | {"--prefix", "--list", "--help"}
        if words[-1] == "--prefix":
            print("directory\t")
            return 0
    elif words[0] == "help":
        suggestions = names | {"dict", "nsh"} if len(words) == 1 else set()
    elif words[0] == "completion":
        suggestions = set(SHELLS) | {"--install", "--print", "--help"}
    elif words[0] == "open":
        print("file\t")
        suggestions = apps.keys() & commands.keys() if len(words) == 1 else set()
    elif "el" in commands:
        executable = commands["el"]
        os.execv(executable, [str(executable), "--workspace-cli", "_complete", *args])
    else:
        return 0
    for name in sorted(suggestions):
        print(f"value\t{name}")
    return 0
