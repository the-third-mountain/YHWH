from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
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
        with (
            patch.dict("os.environ", {"YHWH_INTERFACE": "three"}),
            patch("yhwh.cli.configured_interface", return_value=None),
            patch("yhwh.cli.launch") as launch,
        ):
            dispatch(["open", "--", "android"], self.commands)
            launch.assert_called_once_with("three", ["android"], self.commands)

    def test_bare_command_shows_help(self):
        with redirect_stdout(StringIO()) as output, patch("yhwh.cli.launch") as launch:
            self.assertEqual(dispatch([], self.commands), 0)
        launch.assert_not_called()
        self.assertIn("Usage: yhwh", output.getvalue())

    def test_config_preserves_legacy_settings_and_sets_open_interface(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            legacy = home / ".config/yhwh/rc"
            legacy.parent.mkdir(parents=True)
            previous = "$HOME\n    theme=dark\n"
            legacy.write_text(previous)
            with patch.dict("os.environ", {"HOME": directory}, clear=True), redirect_stdout(StringIO()):
                self.assertEqual(dispatch(["config", "default-interface", "three"], self.commands), 0)
                rc = home / ".rc"
                self.assertTrue(rc.is_symlink())
                self.assertEqual(rc.resolve(), home / ".global/etc/rc")
                self.assertTrue(rc.read_text().startswith(f"# yhwh-origin: {legacy.parent}\n{previous}"))
                self.assertEqual(legacy.read_text(), previous)
                with patch("yhwh.cli.launch") as launch:
                    dispatch(["open", "."], self.commands)
                    launch.assert_called_once_with("three", ["."], self.commands)
                    launch.reset_mock()
                    self.assertEqual(dispatch(["config", "default-interface", "--unset"], self.commands), 0)
                    dispatch(["open", "."], self.commands)
                    launch.assert_called_once_with("el", ["."], self.commands)
