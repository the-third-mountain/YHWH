"""Discover, open, and install YHWH interfaces."""

import importlib.metadata
import os
from pathlib import Path
import re
import shutil
import site
import subprocess
import sys

from .completion import complete, completion
from .install import install


APPS = {
    "el": "YHWH — Toward a pro-human AI apocalypse.",
    "shaddai": "Open the Shaddai terminal workspace.",
    "three": "Open the spatial filesystem interface.",
    "baal": "Open the alternate terminal workspace.",
    "obsidian": "YHWH · a normal Obsidian community plugin.",
    "benammon": "Open the Cinnamon desktop workspace.",
    "sinammon": "Open the Sinammon GTK shell.",
    "qde": "Open the YHWH Plasma desktop.",
    "os": "Build Wnix, the bootable YHWH operating system.",
    "adam": "Build the Android workspace.",
    "health": "Build YHWH Health for Android.",
    "alarm": "Build the Ten Is Time Android alarm.",
    "eve": "Build the iOS workspace.",
}
ALIASES = {"default": "el", "desktop": "el", "shdi": "shaddai", "tty": "baal"}
BUILTINS = {"open", "install", "help", "completion", "commands"}
LEGACY = {
    "add", "append", "ask", "begin", "cd", "code", "commit", "config", "create",
    "cvnt", "do", "ex", "gen", "get", "go", "inbox", "internals", "keys", "ld",
    "list", "lm", "mk", "move", "name", "names", "nm", "nsh", "nu", "prefix",
    "prepend", "ps", "rc", "read", "rename", "review", "run", "search", "set",
    "sh", "shell", "un", "@-get", "@-set",
}
NAME = re.compile(r"[^\s/\x00-\x1f\x7f]+")


def discover():
    commands = {}
    launcher = Path(sys.argv[0]).resolve()
    for directory in os.get_exec_path():
        try:
            with os.scandir(directory or ".") as entries:
                for entry in entries:
                    if not entry.name.startswith("yhwh-"):
                        continue
                    name = entry.name[5:]
                    if name in commands or not NAME.fullmatch(name):
                        continue
                    try:
                        path = Path(entry.path).absolute()
                        if entry.is_file() and os.access(path, os.X_OK) and path.resolve() != launcher:
                            commands[name] = path
                    except (OSError, RuntimeError):
                        continue
        except OSError:
            continue
    return commands


def launch(name, args, commands):
    name = ALIASES.get(name, name)
    executable = commands.get(name)
    if executable is None:
        if name in APPS:
            raise ValueError(f"{name} is unavailable. Run 'yhwh install {name}' or check PATH.")
        raise ValueError(f"unknown command '{name}'. Run 'yhwh --help'.")
    os.execv(executable, [str(executable), *args])


def manual(args, commands):
    if args and args[0] in {"-h", "--help"}:
        print("Usage: yhwh help [COMMAND]\nRead a YHWH manual or open the command's help.")
        return 0
    if args and args[0] in {"nsh", "dict"}:
        return launch("el", ["--workspace-cli", "help", *args], commands)
    if len(args) > 1 or (args and not NAME.fullmatch(args[0])):
        raise ValueError("usage: yhwh help [COMMAND]")
    name = ALIASES.get(args[0], args[0]) if args else "yhwh"
    executable = commands.get(name)
    page = "yhwh" if not args or name == "yhwh" else f"yhwh-{name}"
    prefixes = [Path(sys.prefix), Path(site.USER_BASE), Path.home() / ".global"]
    if executable:
        prefixes.insert(0, executable.parent.parent)
    if man := shutil.which("man"):
        for prefix in prefixes:
            for directory in ("share/man", "usr/share/man"):
                local = prefix / directory / "man1" / f"{page}.1"
                if local.is_file():
                    os.execv(man, [man, "-l", str(local)])
        if subprocess.run([man, "-w", page], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
            os.execv(man, [man, page])
    if executable:
        return launch(name, ["--help"], commands)
    if args and name in LEGACY:
        return launch("el", ["--workspace-cli", name, "--help"], commands)
    if args and name in BUILTINS:
        return dispatch([name, "--help"], commands)
    if name == "yhwh":
        return show_help(commands)
    raise ValueError(f"no installed manual for '{name}'.")


def show_help(commands):
    print("""YHWH — Toward a pro-human AI apocalypse.

Usage: yhwh [COMMAND [ARGUMENTS]]
       yhwh open [INTERFACE] [PATH]

  install      Clone and install an interface with Git and Make
  help         Read the manual for a command
  completion   Install shell tab completion
  commands     List available command names

Running yhwh with no arguments opens El.""")
    if commands:
        print("\nInstalled commands on PATH")
        for name in sorted(commands):
            if name in ALIASES:
                continue
            description = APPS.get(name, f"Run yhwh {name} --help.")
            print(f"  {name:<12} {description}")
    available = sorted(APPS.keys() - commands.keys())
    if available:
        print(f"\nAvailable via yhwh install\n  {' '.join(available)}")
    return 0


def dispatch(args, commands):
    if not args:
        return launch("el", [], commands)
    name, *rest = args
    if name in {"-h", "--help"}:
        return show_help(commands)
    if name == "--version":
        print(importlib.metadata.version("yhwh"))
        return 0
    if name == "commands":
        if rest == ["--help"]:
            print("Usage: yhwh commands\nList built-in and installed command names.")
            return 0
        if rest:
            raise ValueError("usage: yhwh commands")
        names = BUILTINS | (commands.keys() - ALIASES.keys())
        names |= {alias for alias, target in ALIASES.items() if target in commands}
        if "el" in commands:
            names |= LEGACY
        print("\n".join(sorted(names)))
        return 0
    if name == "_complete":
        return complete(rest, commands, APPS, BUILTINS, ALIASES, LEGACY)
    if name == "completion":
        return completion(rest)
    if name == "install":
        return install(rest, ALIASES, APPS)
    if name == "help":
        return manual(rest, commands)
    if name == "open":
        if rest in (["--help"], ["-h"]):
            print("Usage: yhwh open [INTERFACE] [PATH]\nOpen El or select an interface.")
            return 0
        selected = ALIASES.get(rest[0], rest[0]) if rest else None
        if selected in APPS or selected in commands:
            return launch(selected, rest[1:], commands)
        return launch(os.environ.get("YHWH_INTERFACE", "el"), rest, commands)
    if name == "--unix":
        executable = shutil.which(os.environ.get("YHWH_UNIX", "yhwh-unix"))
        if not executable:
            raise ValueError("install yhwh-unix or set YHWH_UNIX.")
        os.execv(executable, [executable, *rest])
    spoken = name.removesuffix(":")
    if name in commands or name in ALIASES:
        return launch(name, rest, commands)
    if spoken in LEGACY:
        return launch("el", ["--workspace-cli", spoken, *rest], commands)
    return launch(name, rest, commands)


def main():
    args = sys.argv[1:]
    script_name = Path(sys.argv[0]).name
    alias = script_name.removeprefix("yhwh-")
    if script_name.startswith("yhwh-") and alias in ALIASES:
        args = [alias, *args]
    try:
        return dispatch(args, discover())
    except (OSError, ValueError) as error:
        print(f"yhwh: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
