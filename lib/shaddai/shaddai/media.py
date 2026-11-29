"""Identify local media and provide mpv playback in the host terminal."""

import asyncio
from contextlib import suppress
import mimetypes
import os
import shutil
import signal
import subprocess
import sys


IMAGE_SUFFIXES = {
    ".apng", ".avif", ".bmp", ".gif", ".heic", ".heif", ".ico", ".jpeg", ".jpg",
    ".jxl", ".png", ".svg", ".tif", ".tiff", ".webp",
}
VIDEO_SUFFIXES = {
    ".avi", ".flv", ".m2ts", ".m4v", ".mkv", ".mov", ".mp4", ".mpeg", ".mpg",
    ".mxf", ".ogv", ".vob", ".webm", ".wmv",
}


def media_kind(path, *, inspect_contents=False):
    if inspect_contents:
        # Try the system's file signatures when a file fails to open as text.
        try:
            result = subprocess.run(["file", "-bL", "--mime-type", "--", path],
                                    capture_output=True, text=True, timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            return None
        mime = result.stdout.strip() if not result.returncode else ""
    else:
        suffix = path.suffix.lower()
        if suffix in IMAGE_SUFFIXES:
            return "image"
        if suffix in VIDEO_SUFFIXES:
            return "video"
        mime = mimetypes.guess_type(path.name)[0] or ""
    kind = mime.partition("/")[0]
    return kind if kind in ("image", "video") else None


def find_player(environment, profile):
    return (shutil.which("mpv", path=environment.get("PATH"))
            or shutil.which("mpv")
            or shutil.which("mpv", path=str(profile / "bin")))


def installer_command(profile):
    if sys.platform.startswith("linux"):
        for name, args in (
            ("apt-get", ["install"]),
            ("pacman", ["-S", "--needed"]),
            ("dnf", ["install"]),
            ("zypper", ["install"]),
            ("apk", ["add"]),
        ):
            if manager := shutil.which(name):
                command = [manager, *args, "mpv"]
                if os.geteuid() == 0:
                    return command
                if elevate := shutil.which("sudo") or shutil.which("doas"):
                    return [elevate, *command]
                break
    elif sys.platform == "darwin" and (brew := shutil.which("brew")):
        return [brew, "install", "mpv"]

    if nix := shutil.which("nix"):
        profile.parent.mkdir(parents=True, exist_ok=True)
        return [nix, "--extra-experimental-features", "nix-command flakes",
                "profile", "install", "--profile", str(profile), "nixpkgs#mpv"]
    raise FileNotFoundError("Install mpv with terminal video output. No usable package manager was found.")


async def terminal_process(command, **options):
    process = await asyncio.create_subprocess_exec(*command, **options)
    try:
        return await process.wait()
    finally:
        if process.returncode is None:
            with suppress(ProcessLookupError):
                process.terminate()
            try:
                await asyncio.wait_for(process.wait(), 2)
            except TimeoutError:
                with suppress(ProcessLookupError):
                    process.kill()
                await process.wait()


async def install_player(environment, profile):
    command = installer_command(profile)
    print("Installing mpv for terminal video playback…", flush=True)
    status = await terminal_process(command)
    if status in (-signal.SIGINT, 130):
        raise OSError("mpv installation cancelled.")
    if status:
        raise OSError(f"Could not install mpv (installer exited {status}).")
    if program := find_player(environment, profile):
        return program
    raise FileNotFoundError("mpv installation finished, but Shaddai could not find the player.")


def player_command(program, path, environment):
    terminal = environment.get("TERM", "")
    kitty = terminal in ("xterm-kitty", "xterm-ghostty")
    true_color = kitty or environment.get("COLORTERM", "").lower() in ("truecolor", "24bit")
    return [
        program, "--no-config", "--no-load-scripts", "--no-ytdl", "--no-autoload-files",
        "--vo=kitty,tct" if kitty else "--vo=tct",
        f"--vo-tct-256={'yes' if terminal == 'linux' or not true_color else 'no'}",
        "--input-terminal=yes", "--msg-level=all=error", "--image-display-duration=inf",
        "--", str(path),
    ]
