from pathlib import Path
import unittest
from unittest.mock import patch

from yhwh.cli import dispatch


class OpenTests(unittest.TestCase):
    def setUp(self):
        self.commands = {"el": Path("/bin/yhwh-el"), "os": Path("/bin/yhwh-os")}

    def test_android_selects_an_emulated_app(self):
        with patch("yhwh.cli.open_android") as emulator:
            dispatch(["open", "android", "--headless"], self.commands)
            emulator.assert_called_once_with("adam", ["--headless"], self.commands)
            emulator.reset_mock()
            dispatch(["open", "android", "health", "--apk", "my build.apk"], self.commands)
            emulator.assert_called_once_with("health", ["--apk", "my build.apk"], self.commands)

    def test_wnix_uses_the_os_launcher(self):
        with patch("yhwh.cli.launch") as launch:
            dispatch(["open", "wnix", "--iso", "my image.iso"], self.commands)
            launch.assert_called_once_with("os", ["open", "--iso", "my image.iso"], self.commands)

    def test_native_alias_preserves_path(self):
        with patch("yhwh.cli.launch") as launch:
            dispatch(["open", "desktop", "my document.md"], self.commands)
            launch.assert_called_once_with("el", ["my document.md"], self.commands)

    def test_double_dash_treats_target_name_as_path(self):
        with patch.dict("os.environ", {"YHWH_INTERFACE": "three"}), patch("yhwh.cli.launch") as launch:
            dispatch(["open", "--", "android"], self.commands)
            launch.assert_called_once_with("three", ["android"], self.commands)
