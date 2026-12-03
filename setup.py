from pathlib import Path

from setuptools import setup


if not (Path(__file__).parent / "src/python/yhwh/prefix/bin/yhwh").is_file():
    raise SystemExit("YHWH's Python distribution needs the built app. Run make pypi.")

setup()
