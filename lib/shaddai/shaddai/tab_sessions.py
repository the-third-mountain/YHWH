"""Register a Shaddai window with the same per-user directory as yhwh ps."""

import json
import os
from pathlib import Path
from stat import S_ISDIR
from tempfile import gettempdir
from time import time_ns
from uuid import uuid4

from .config import atomic_write


class WindowSession:
    def __init__(self):
        uid = os.getuid()
        directory = Path(os.environ.get("XDG_RUNTIME_DIR") or gettempdir()) / f"yhwh-sessions-{uid}"
        directory.mkdir(mode=0o700, exist_ok=True)
        info = directory.lstat()
        if not S_ISDIR(info.st_mode) or info.st_uid != uid or info.st_mode & 0o077:
            raise OSError(f"YHWH’s session directory must be private: {directory}")
        self.id = f"{time_ns() // 1_000_000:013d}-{uuid4()}"
        self.filename = directory / f"{self.id}.json"
        self.snapshot = None

    def update(self, tabs, active):
        data = json.dumps({"pid": os.getpid(), "tabs": tabs, "active": active}).encode()
        if data != self.snapshot:
            atomic_write(self.filename, data)
            self.snapshot = data

    def close(self):
        self.filename.unlink(missing_ok=True)
