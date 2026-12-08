"""Install an interface from its Git checkout."""

import argparse
import fcntl
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from .config import default_prefix


def install(args, aliases, apps):
    parser = argparse.ArgumentParser(
        prog="yhwh install",
        description="Clone the interface repository and run make install in its checkout.",
    )
    parser.add_argument("names", nargs="*", metavar="NAME")
    parser.add_argument("--prefix", type=Path, help="Installation prefix passed to Make (default: ~/.global)")
    parser.add_argument("--list", action="store_true", help="List known interfaces")
    options = parser.parse_args(args)
    if options.list:
        print("\n".join(sorted(apps)))
        return 0
    if not options.names:
        parser.error("supply at least one interface name or use --list")
    names = list(dict.fromkeys(aliases.get(name, name) for name in options.names))
    for name in names:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
            parser.error(f"invalid interface name: {name}")

    tools = {}
    for program in ("git", "make"):
        tools[program] = shutil.which(program)
        if not tools[program]:
            raise ValueError(f"install {program} and add it to PATH before running yhwh install.")
    prefix = (options.prefix or Path(os.environ.get("PREFIX") or default_prefix())).expanduser().resolve()
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    sources = data.expanduser().resolve() / "yhwh" / "src"
    sources.mkdir(parents=True, exist_ok=True)
    base = os.environ.get("YHWH_REPO_BASE") or "https://github.com/the-third-mountain"
    local = Path(base).expanduser()
    repositories = dict.fromkeys(f"yhwh-{'shaddai' if name == 'shdi' else name}" for name in names)
    for repo in repositories:
        url = str(local.resolve() / repo) if local.is_dir() else f"{base.rstrip('/')}/{repo}.git"
        checkout = sources / repo
        with (sources / f".{repo}.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            stage = "clone"
            try:
                if not checkout.exists():
                    with tempfile.TemporaryDirectory(prefix=f".{repo}-", dir=sources) as workdir:
                        staged = Path(workdir) / repo
                        subprocess.run([tools["git"], "clone", "--", url, str(staged)], check=True)
                        staged.rename(checkout)
                else:
                    stage = "update"
                    subprocess.run([tools["git"], "-C", str(checkout), "pull", "--quiet", "--ff-only"], check=True)
                stage = "make install"
                subprocess.run(
                    [tools["make"], "install", f"PREFIX={prefix}", f"PYTHON={sys.executable}"],
                    cwd=checkout,
                    check=True,
                )
            except subprocess.CalledProcessError as error:
                raise ValueError(f"{repo}: {stage} failed with exit status {error.returncode}.") from None
        print(f"Installed {repo} with prefix {prefix}.", flush=True)
    bin_dir = str(prefix / "bin")
    if bin_dir not in os.get_exec_path():
        print(f"Add {bin_dir} to PATH to launch the installed interfaces.")
    return 0
