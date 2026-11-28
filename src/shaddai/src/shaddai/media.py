"""Identify local media and select an mpv output for the host terminal."""

import mimetypes
import shutil
import subprocess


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


def player_command(path, environment):
    program = shutil.which("mpv", path=environment.get("PATH"))
    if not program:
        raise FileNotFoundError("Install mpv with terminal video output to view images and videos.")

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
