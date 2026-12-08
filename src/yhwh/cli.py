"""Discover, open, and install YHWH interfaces."""

import importlib.metadata
import os
from pathlib import Path
import re
import shutil
import site
import subprocess
import sys

from .android import APPS as ANDROID_APPS, open_android
from .completion import complete, completion
from .config import DEFAULT_INTERFACE, config, configured_interface, default_prefix
from .install import install
from .tab_navigation import change_directory


FORMS = {
    "el": "yhwh El(ectron) app, the new world shell (default).",
    "shdi": "yhwh TTY interface. From שדי, bc TTYs.",
    "shaddai": "yhwh TTY interface, but different.",
    "obsidian": "yhwh Obsidian community plugin.",
    "benammon": "yhwh GTK desktop app.",
    "sinammon": "yhwh GTK window manager and desktop environment.",
    "three": "yhwh 3D interface.",
    "qde": "yhwh KDE window manager and desktop environment.",
    "os": "yhwh bootable operating system (Wnix).",
}
APPS = {
    **FORMS,
    "adam": "Build the Android workspace.",
    "health": "Build YHWH Health for Android.",
    "alarm": "Build the Ten Is Time Android alarm.",
    "eve": "Build the iOS workspace.",
}
ALIASES = {"default": "el", "desktop": "el", "tty": "shaddai", "baal": "shaddai"}
BUILTINS = {"open", "install", "help", "completion", "commands", "config", "cd"}
LEGACY = {
    "add", "append", "ask", "begin", "code", "commit", "create",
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
    prefixes = [default_prefix(), Path(sys.prefix), Path(site.USER_BASE)]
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
    print("""YHWH appears in many forms.

Usage: yhwh [NAME [ARGUMENTS]]
       yhwh open [TARGET [ARGUMENTS]]
""")
    for name, description in FORMS.items():
        print(f"  {name:<12} {description}")

    print("""
Commands
  open         Open a desktop interface, an Android app, or Wnix
  cd           Change the working directory of the running app
  config       Read or set the default interface in ~/.rc
  install      Clone and install an interface with Git and Make
  help         Read the manual for a command
  completion   Install shell tab completion
  commands     List available command names

Use 'yhwh el' to launch El or 'yhwh open .' to open this directory.""")
    additional = sorted(commands.keys() - FORMS.keys() - ALIASES.keys())
    if additional:
        print("\nMore installed commands")
        for name in additional:
            print(f"  {name:<12} {APPS.get(name, f'Run yhwh {name} --help.')}")
    available = sorted(APPS.keys() - FORMS.keys() - commands.keys())
    if available:
        print(f"\nMore interfaces via yhwh install\n  {' '.join(available)}")
    return 0


def open_interface(args, commands):
    if args and args[0] in {"-h", "--help"}:
        print("""Usage: yhwh open [INTERFACE] [PATH]
       yhwh open {adam,health,alarm} [--avd NAME] [--apk PATH] [--headless]
       yhwh open android [adam|health|alarm] [OPTIONS]
       yhwh open wnix [--iso PATH]

Open a native interface, an Android app in the emulator, or Wnix in QEMU.
For paths, use the interface set by 'yhwh config default-interface', or El
when a default has not been set. Use 'yhwh open -- PATH' for a path that
matches an interface name. Android uses a Galaxy S26 Ultra-style virtual
device with stock Android.""")
        return 0

    target, *rest = args or [""]
    if target == "android":
        target = rest.pop(0) if rest and rest[0] in ANDROID_APPS else "adam"
    if target in ANDROID_APPS:
        return open_android(target, rest, commands)
    if target in {"wnix", "os"}:
        return launch("os", ["open", *rest], commands)
    if target == "eve":
        raise ValueError("Emulated mobile launches currently support Android. Run 'yhwh eve' to build Eve.")
    selected = ALIASES.get(target, target)
    if selected in APPS or selected in commands:
        return launch(selected, rest, commands)
    default = configured_interface() or os.environ.get("YHWH_INTERFACE") or DEFAULT_INTERFACE
    return launch(default, rest if target == "--" else args, commands)


def dispatch(args, commands):
    if not args:
        return show_help(commands)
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
        names |= {alias for alias, target in ALIASES.items() if alias != "baal" and target in commands}
        if "el" in commands:
            names |= LEGACY
        print("\n".join(sorted(names)))
        return 0
    if name == "_complete":
        return complete(rest, commands, APPS, BUILTINS, ALIASES, LEGACY, android=ANDROID_APPS)
    if name == "completion":
        return completion(rest)
    if name == "install":
        return install(rest, ALIASES, APPS)
    if name == "config":
        interfaces = (APPS.keys() | commands.keys()) - ANDROID_APPS.keys() - {"os", "eve", "wnix", "android"}
        return config(rest, interfaces, ALIASES)
    if name == "help":
        return manual(rest, commands)
    if name == "open":
        return open_interface(rest, commands)
    if name == "cd":
        return change_directory(rest)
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
    except (OSError, RuntimeError, ValueError) as error:
        print(f"yhwh: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
