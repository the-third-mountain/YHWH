"""Open YHWH Android apps in the Android Emulator."""

import argparse
import fcntl
import os
from pathlib import Path
import platform
import re
import shutil
import site
import subprocess
import sys
import time


APPS = {
    "adam": (
        "com.thedynamiclinker.yhwh",
        "var/tmp/yhwh/mobile/yhwh-debug.apk",
        "android-apk",
    ),
    "health": (
        "com.thedynamiclinker.yhwh.health",
        "build/outputs/apk/debug/yhwh-health-debug.apk",
        "build",
    ),
    "alarm": (
        "com.thedynamiclinker.yhwh.tenistime",
        "build/outputs/apk/debug/ten-is-time-debug.apk",
        "build",
    ),
}
DEFAULT_AVD = "YHWH_Galaxy_S26_Ultra"
# Galaxy S26 Ultra panel geometry, using a stock Android system image.
DEFAULT_DISPLAY_SETTINGS = {
    "avd.ini.displayname": "Galaxy S26 Ultra (YHWH)",
    "hw.lcd.width": "1440",
    "hw.lcd.height": "3120",
    "hw.lcd.density": "500",
    "hw.mainKeys": "no",
    "hw.dPad": "no",
    "hw.ramSize": "4G",
    "showDeviceFrame": "no",
    "skin.name": "1440x3120",
    "skin.path": "_no_skin",
}


def _sdk_root():
    home = Path.home()
    roots = [
        Path(value).expanduser()
        for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT")
        if (value := os.environ.get(key))
    ]
    if emulator := shutil.which("emulator"):
        roots.append(Path(emulator).parent.parent)
    roots += [home / "Android/Sdk", home / "Library/Android/sdk"]
    if sys.platform == "linux":
        roots.extend(sorted(Path("/nix/store").glob("*-androidsdk/libexec/android-sdk")))
    for root in roots:
        if (root / "emulator/emulator").is_file() and (root / "platform-tools/adb").is_file():
            return root.absolute()
    raise ValueError(
        "install Android Emulator and SDK Platform-Tools, then set ANDROID_HOME "
        "to the Android SDK directory."
    )


def _avd_home():
    for key in ("ANDROID_AVD_HOME", "ANDROID_EMULATOR_HOME", "ANDROID_USER_HOME", "ANDROID_SDK_HOME"):
        if value := os.environ.get(key):
            path = Path(value).expanduser().absolute()
            if key == "ANDROID_AVD_HOME":
                return path
            if key == "ANDROID_SDK_HOME":
                return path / ".android/avd"
            return path / "avd"
    return Path.home() / ".android/avd"


def _find_apk(name, argument, commands, env):
    if argument:
        apk = argument.expanduser().absolute()
        if not apk.is_file() or apk.suffix.lower() != ".apk":
            raise ValueError(f"APK file not found: {apk}")
        return apk

    repo = f"yhwh-{name}"
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    cwd = Path.cwd()
    roots = [data.expanduser() / "yhwh/src", Path(__file__).resolve().parents[3]]
    if base := os.environ.get("YHWH_REPO_BASE"):
        local = Path(base).expanduser()
        if local.is_dir():
            roots.insert(0, local)
    if root := os.environ.get("ROOT"):
        roots.append(Path(root).expanduser() / "src/the-third-mountain")
    for base in (cwd, *cwd.parents):
        roots.extend([base, base / "src/the-third-mountain"])
    checkout = None
    for root in roots:
        path = root if root.name == repo else root / repo
        if (path / "Makefile").is_file() and (path / "bin" / repo).is_file():
            checkout = path
            break
    _, artifact, target = APPS[name]
    if checkout and (apk := checkout / artifact).is_file():
        return apk.absolute()

    prefixes = [Path(sys.prefix), Path(site.USER_BASE), Path.home() / ".global", Path.home() / ".local"]
    if prefix := os.environ.get("PREFIX"):
        prefixes.insert(0, Path(prefix).expanduser())
    if launcher := commands.get(name):
        prefixes.insert(0, Path(launcher).absolute().parent.parent)
    for prefix in prefixes:
        apk = prefix / "share" / repo / f"{repo}-debug.apk"
        if apk.is_file():
            return apk.absolute()
    if not checkout:
        raise ValueError(f"no local {repo} APK found. Run 'yhwh install {name}' or supply --apk PATH.")
    if not (make := shutil.which("make")):
        raise ValueError(f"install make to build {repo}, or supply --apk PATH.")
    build = [make, "-C", checkout, target]
    if name == "adam":
        build.append("YHWH_ANDROID_SIDE_BY_SIDE=0")
    if name != "alarm" and not os.environ.get("EL_SOURCE"):
        el = checkout.parent / "yhwh-el"
        if (el / "src/lib/paths.cjs").is_file():
            build.append(f"EL_SOURCE={el}")
    # Let these projects use their own SDK and JDK setup on NixOS.
    build_env = None if Path("/etc/NIXOS").is_file() else env
    print(f"Building {repo}…", flush=True)
    if subprocess.run(build, env=build_env).returncode:
        raise ValueError(f"{repo} build failed. See the build output or supply --apk PATH.")
    apk = checkout / artifact
    if not apk.is_file():
        raise ValueError(f"{repo} build produced no APK at {apk}.")
    return apk.absolute()


def _create_avd(sdk, avd_home, env):
    abi = "arm64-v8a" if platform.machine() in {"aarch64", "arm64"} else "x86_64"
    images = sdk / "system-images/android-36"
    tag = next(
        (
            item for item in ("default", "google_apis", "google_apis_playstore")
            if (images / item / abi / "system.img").is_file()
        ),
        None,
    )
    if not tag:
        raise ValueError(
            f"install an Android 16 (API 36) emulator system image for {abi} in {sdk}, "
            "or choose an existing Android Virtual Device with --avd NAME."
        )
    managers = sorted(sdk.glob("cmdline-tools/*/bin/avdmanager"), reverse=True)
    if not managers:
        raise ValueError(
            "install Android SDK Command-Line Tools to create the default virtual device, "
            "or create one in Android Studio and use --avd NAME."
        )
    package = f"system-images;android-36;{tag};{abi}"
    result = subprocess.run(
        [managers[0], "create", "avd", "--name", DEFAULT_AVD, "--package", package],
        input="no\n", text=True, env=env, capture_output=True, timeout=60,
    )
    if result.returncode:
        raise ValueError(f"could not create {DEFAULT_AVD}. {(result.stderr or result.stdout).strip()}")
    config = avd_home / f"{DEFAULT_AVD}.avd/config.ini"
    settings = dict(line.split("=", 1) for line in config.read_text().splitlines() if "=" in line)
    settings.update(DEFAULT_DISPLAY_SETTINGS)
    config.write_text("".join(f"{key}={value}\n" for key, value in settings.items()))


def _running_avd(adb, env, name):
    devices = subprocess.run([adb, "devices"], env=env, capture_output=True, text=True, timeout=10)
    if devices.returncode:
        raise ValueError(f"adb could not list emulators. {devices.stderr.strip()}")
    for line in devices.stdout.splitlines():
        if not (match := re.fullmatch(r"(emulator-\d+)\s+device\s*", line)):
            continue
        serial = match[1]
        result = subprocess.run(
            [adb, "-s", serial, "emu", "avd", "name"],
            env=env, capture_output=True, text=True, timeout=10,
        )
        if result.returncode == 0 and result.stdout.splitlines()[:1] == [name]:
            return serial
    return None


def _start_avd(sdk, adb, avd_home, options, env):
    name = options.avd
    emulator = sdk / "emulator/emulator"
    process = None
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache").expanduser() / "yhwh"
    log = cache / f"android-{name}.log"
    start_deadline = time.monotonic() + 240
    try:
        if not (serial := _running_avd(adb, env, name)):
            if options.avd == DEFAULT_AVD and not (avd_home / f"{name}.ini").is_file():
                _create_avd(sdk, avd_home, env)
            available = subprocess.run(
                [emulator, "-list-avds"], env=env, capture_output=True, text=True, timeout=15,
            )
            if available.returncode:
                raise ValueError(f"could not list virtual devices. {available.stderr.strip()}")
            if name not in available.stdout.splitlines():
                raise ValueError(f"virtual device '{name}' was not found. Run 'emulator -list-avds'.")
            cache.mkdir(parents=True, exist_ok=True)
            launch = [emulator, "-avd", name, "-no-boot-anim"]
            if options.headless:
                launch += ["-no-window", "-no-audio", "-gpu", "swiftshader"]
            print(f"Starting {name}…", flush=True)
            with log.open("w") as stream:
                process = subprocess.Popen(
                    launch, env=env, stdin=subprocess.DEVNULL, stdout=stream,
                    stderr=subprocess.STDOUT, start_new_session=True,
                )
        while time.monotonic() < start_deadline:
            if process and process.poll() is not None:
                raise ValueError(f"emulator '{name}' exited during startup. See {log}.")
            serial = serial or _running_avd(adb, env, name)
            if serial:
                boot = subprocess.run(
                    [adb, "-s", serial, "shell", "getprop", "sys.boot_completed"],
                    env=env, capture_output=True, text=True, timeout=10,
                )
                if (
                    boot.returncode == 0 and boot.stdout.strip() == "1"
                    and serial == _running_avd(adb, env, name)
                ):
                    return serial
                if boot.returncode:
                    serial = None
            time.sleep(2)
        raise ValueError(f"timed out waiting for '{name}' to boot. See {log} if YHWH started it.")
    except BaseException:
        if process and process.poll() is None:
            process.terminate()
        raise


def open_android(name, args, commands):
    """Install and open one YHWH app on the chosen Android virtual device."""
    parser = argparse.ArgumentParser(
        prog="yhwh open android" if name == "adam" else f"yhwh open {name}",
        description="Open on a Galaxy S26 Ultra-style virtual device with stock Android 16.",
    )
    parser.add_argument("--apk", type=Path, help="install this APK")
    parser.add_argument("--avd", default=DEFAULT_AVD, metavar="NAME", help="use this virtual device")
    parser.add_argument("--headless", action="store_true", help="start the emulator without a window")
    options = parser.parse_args(args)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", options.avd):
        parser.error("invalid virtual device name")
    sdk = _sdk_root()
    avd_home = _avd_home()
    avd_home.mkdir(parents=True, exist_ok=True)
    env = os.environ | {
        "ANDROID_HOME": str(sdk), "ANDROID_SDK_ROOT": str(sdk), "ANDROID_AVD_HOME": str(avd_home),
    }
    adb = sdk / "platform-tools/adb"
    apk = _find_apk(name, options.apk, commands, env)
    try:
        with (avd_home / f".{options.avd}.yhwh.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            serial = _start_avd(sdk, adb, avd_home, options, env)
            install = subprocess.run(
                [adb, "-s", serial, "install", "-r", apk],
                env=env, capture_output=True, text=True, timeout=180,
            )
            if install.returncode:
                raise ValueError(f"could not install {apk.name} on '{options.avd}'. {(install.stderr or install.stdout).strip()}")
            package, _, _ = APPS[name]
            launch = subprocess.run(
                [
                    adb, "-s", serial, "shell", "am", "start", "-W",
                    "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER",
                    "-n", f"{package}/.MainActivity",
                ],
                env=env, capture_output=True, text=True, timeout=60,
            )
            if launch.returncode or "Status: ok" not in launch.stdout:
                raise ValueError(f"Android could not open {package}. {(launch.stderr or launch.stdout).strip()}")
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"an Android SDK command timed out after {error.timeout} seconds.") from None
    print(f"Opened {package} on {options.avd} ({serial}).")
    return 0
