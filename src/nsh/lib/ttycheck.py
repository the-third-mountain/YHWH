import os
import pty
import select
import shlex
import sys
import tempfile
import time
from pathlib import Path


def exercise(shell, directory):
    commands = directory / "commands"
    commands.mkdir()
    command = commands / "nshprobe-command"
    command.write_text("#!/bin/sh\nprintf 'command complete\\n'\n")
    command.chmod(0o755)
    (directory / "nshprobe-file").write_text("file complete\n")
    environment = dict(os.environ, HOME=str(directory), INPUTRC="/dev/null",
                       PS1="nsh> ", TERM="xterm")
    environment.pop("ENV", None)
    pid, terminal = pty.fork()
    if pid == 0:
        try:
            os.chdir(directory)
            os.execve(shell, [shell, "-i"], environment)
        except OSError as error:
            os.write(2, str(error).encode())
            os._exit(126)

    pending = b""

    def expect(marker):
        nonlocal pending
        deadline = time.monotonic() + 5
        while marker not in pending:
            timeout = max(0, deadline - time.monotonic())
            if not select.select([terminal], [], [], timeout)[0]:
                raise RuntimeError(f"expected {marker!r}, got {pending!r}")
            pending += os.read(terminal, 4096)
        end = pending.index(marker) + len(marker)
        seen, pending = pending[:end], pending[end:]
        return seen

    try:
        expect(b"nsh> ")
        os.write(terminal, f"export PATH={shlex.quote(str(commands))}:$PATH\n".encode())
        expect(b"nsh> ")
        os.write(terminal, b"nshprobe-\t\n")
        expect(b"command complete")
        expect(b"nsh> ")
        os.write(terminal, b"cat nshprobe-\t\n")
        expect(b"file complete")
        expect(b"nsh> ")
        os.write(terminal, b"\x0c")
        redraw = expect(b"nsh> ")
        if b"\x1b[H" not in redraw or b"\x1b[2J" not in redraw:
            raise RuntimeError(f"Ctrl-L did not clear the screen: {redraw!r}")
        os.write(terminal, b"exit\n")
    finally:
        os.close(terminal)
        os.waitpid(pid, 0)


with tempfile.TemporaryDirectory(prefix="nsh-tty-") as temporary:
    exercise(os.path.abspath(sys.argv[1]), Path(temporary))
print("sh terminal: PATH, context-sensitive Tab, and Ctrl-L passed")
