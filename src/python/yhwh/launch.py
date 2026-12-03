"""Launch YHWH's installed Unix prefix."""

import argparse
import errno
import os
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from ._version import __version__


PREFIX = Path(__file__).resolve().parent / "prefix"
TTY_COMMANDS = {"shaddai", "el-shaddai", "yhwh-tty"}


def runtime_directory():
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return cache / "yhwh" / "runtime" / f"{__version__}-{sys.platform}-{platform.machine()}"


def environment():
    env = os.environ.copy()
    env["YHWH_LAUNCHER_DIR"] = str(Path(sys.argv[0]).absolute().parent)
    env.setdefault("YHWH_HOME", str(PREFIX))
    env.setdefault("SHADDAI_PYTHON", sys.executable)
    modules = runtime_directory() / "node_modules"
    if modules.is_dir():
        env["NODE_PATH"] = os.pathsep.join(filter(None, [str(modules), env.get("NODE_PATH")]))
    return env


def main():
    if os.name != "posix":
        sys.exit("YHWH's command-line and terminal interfaces require a Unix host.")
    command = Path(sys.argv[0]).name
    env = environment()
    if command not in TTY_COMMANDS | {"shaddai-fonts"}:
        node = env.get("YHWH_NODE", "node")
        if not shutil.which(node):
            sys.exit("YHWH requires Node.js 24.15+ or 22.22.2+ on the corresponding LTS line. Set YHWH_NODE to its executable or add it to PATH.")
    executable = PREFIX / "bin" / command
    os.execve(executable, [str(executable), *sys.argv[1:]], env)


def install_runtime():
    parser = argparse.ArgumentParser(description="Install YHWH's native desktop dependencies in the user cache.")
    parser.add_argument("--host-electron", action="store_true", help="Use this host's Electron via YHWH_ELECTRON or PATH.")
    args = parser.parse_args()
    if os.name != "posix":
        sys.exit("YHWH's native runtime setup requires a Unix host.")
    env = environment()
    node = env.get("YHWH_NODE", "node")
    if not shutil.which(node) or not shutil.which("npm"):
        sys.exit("Install Node.js and npm before running yhwh-runtime.")
    target = runtime_directory()
    if target.is_dir():
        print(f"YHWH runtime is installed at {target}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".install-", dir=target.parent) as directory:
        staged = Path(directory) / "runtime"
        shutil.copytree(PREFIX / "runtime", staged)
        env["PATH"] = os.pathsep.join([str(Path(shutil.which(node)).absolute().parent), env.get("PATH", "")])
        try:
            subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=staged, env=env, check=True)
            subprocess.run([node, "-e", "require('node-pty')"], cwd=staged, env=env, check=True)
            host_electron = env.get("YHWH_ELECTRON") or shutil.which("electron")
            if not (args.host_electron or host_electron or Path("/etc/NIXOS").is_file()):
                subprocess.run([node, "node_modules/electron/install.js"], cwd=staged, env=env, check=True)
            try:
                staged.rename(target)
            except OSError as error:
                if error.errno not in {errno.EEXIST, errno.ENOTEMPTY} or not target.is_dir():
                    raise
        except subprocess.CalledProcessError as error:
            sys.exit(f"YHWH runtime setup failed with status {error.returncode}.")
    print(f"YHWH runtime is installed at {target}")
