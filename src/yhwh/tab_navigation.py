"""Send directory changes to the currently running workspace."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time


def open_windows():
    uid = os.getuid() if hasattr(os, "getuid") else "user"
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir())
    registry = runtime / f"yhwh-sessions-{uid}"
    if not registry.exists():
        return []
    info = registry.lstat()
    if registry.is_symlink() or not registry.is_dir() or (uid != "user" and (info.st_uid != uid or info.st_mode & 0o077)):
        raise ValueError(f"YHWH's session directory must be private: {registry}")
    windows = []
    display = os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")
    for filename in sorted(registry.glob("*.json")):
        if not re.fullmatch(r"\d{13}-[a-f\d-]{36}\.json", filename.name):
            continue
        try:
            record = json.loads(filename.read_text())
            pid = record["pid"]
            if type(pid) is not int or pid <= 0:
                continue
            if display and record.get("display") not in (None, display):
                continue
            if os.name != "nt":
                os.kill(pid, 0)
            tabs = [tab for tab in record["tabs"] if supports_navigation(tab)]
            if tabs:
                windows.append((record.get("active"), tabs))
        except (LookupError, AttributeError, TypeError, ValueError, OSError):
            continue
    return windows


def supports_navigation(tab):
    anchor = Path(tab.get("anchor", ""))
    if not anchor.is_absolute() or anchor.name != "@" or not anchor.is_file():
        return False
    if tab.get("navigation") is True:
        return True
    try:
        preview = (anchor.parent / "navigation-preview").lstat()
        return stat.S_ISREG(preview.st_mode) and time.time() - preview.st_mtime < 10
    except OSError:
        return False


def send_cd(tab, directory):
    anchor = Path(tab["anchor"])
    if not anchor.is_absolute() or anchor.name != "@":
        raise ValueError("Invalid YHWH tab anchor.")
    with tempfile.TemporaryDirectory(prefix="cd-", dir=anchor.parent) as request:
        request = Path(request)
        staging = request / "draft"
        staging.write_text(json.dumps(str(directory)))
        staging.rename(request / "path")
        # Notify the app only after the complete request is ready.
        ready = request.parent / f"{request.name}.ready"
        ready.touch()
        try:
            response = request / "reply"
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline and anchor.is_file():
                try:
                    result = json.loads(response.read_text())
                except FileNotFoundError:
                    time.sleep(0.025)
                    continue
                if result.get("error"):
                    raise ValueError(result["error"])
                return
            raise ValueError("The YHWH tab closed or did not respond.")
        finally:
            ready.unlink(missing_ok=True)


def change_directory(args):
    parser = argparse.ArgumentParser(prog="yhwh cd", description="Change the directory of the running YHWH tab.")
    parser.add_argument("-a", "--all", action="store_true", help="change every open shell tab")
    parser.add_argument("directory", nargs="?", default="~")
    options = parser.parse_args(args)
    directory = Path(os.path.abspath(os.path.expanduser(options.directory)))
    if not directory.is_dir():
        raise ValueError(f"Choose an existing directory: {options.directory}")
    windows = open_windows()
    if not windows:
        raise ValueError("No running YHWH tabs support directory changes.")
    if options.all:
        tabs = [tab for _, group in windows for tab in group]
    else:
        anchor = os.environ.get("YHWH_TAB_ANCHOR")
        invoking = next((tab for _, group in windows for tab in group if tab["anchor"] == anchor), None)
        active, group = windows[-1]
        tabs = [invoking or next((tab for tab in group if tab["id"] == active), group[0])]
    with ThreadPoolExecutor(max_workers=min(16, len(tabs))) as pool:
        pending = [pool.submit(send_cd, tab, directory) for tab in tabs]
    failures = [result.exception() for result in pending if result.exception() is not None]
    if failures:
        if len(tabs) == 1:
            raise failures[0]
        raise ValueError(f"Changed {len(tabs) - len(failures)} of {len(tabs)} tabs. {failures[0]}")
    return 0
