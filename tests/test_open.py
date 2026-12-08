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
        installed = {**self.commands, "baal": Path("/bin/yhwh-baal"), "custom": Path("/bin/yhwh-custom")}
        with redirect_stdout(StringIO()) as output, patch("yhwh.cli.launch") as launch:
            self.assertEqual(dispatch([], installed), 0)
        launch.assert_not_called()
        help_text = output.getvalue()
        self.assertIn("Usage: yhwh", help_text)
        forms = help_text.split("\n\n", 3)[2]
        self.assertEqual([line.split()[0] for line in forms.splitlines()],
                         ["el", "shdi", "shaddai", "obsidian", "benammon", "sinammon", "three", "qde", "os"])
        self.assertNotIn("  baal ", help_text)
        self.assertIn("  custom ", help_text)

    def test_restored_terminal_names_select_separate_entrypoints(self):
        commands = {
            "shdi": Path("/bin/yhwh-shdi"),
            "shaddai": Path("/bin/yhwh-shaddai"),
            "baal": Path("/bin/yhwh-baal"),
        }
        with patch("yhwh.cli.os.execv") as execute:
            dispatch(["shdi", "--text", "my document.md"], commands)
            execute.assert_called_once_with(commands["shdi"], ["/bin/yhwh-shdi", "--text", "my document.md"])
            execute.reset_mock()
            dispatch(["open", "shaddai", "my document.md"], commands)
            execute.assert_called_once_with(commands["shaddai"], ["/bin/yhwh-shaddai", "my document.md"])
            execute.reset_mock()
            dispatch(["baal", "--help"], commands)
            execute.assert_called_once_with(commands["shaddai"], ["/bin/yhwh-shaddai", "--help"])

    def test_install_accepts_both_names_for_the_shared_terminal_checkout(self):
        def run(command, **_options):
            if command[:2] == ["/bin/git", "clone"]:
                Path(command[-1]).mkdir()

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict("os.environ", {"HOME": directory, "XDG_DATA_HOME": directory, "YHWH_REPO_BASE": directory}),
            patch("yhwh.install.shutil.which", side_effect=lambda command: f"/bin/{command}"),
            patch("yhwh.install.subprocess.run", side_effect=run) as execute,
            redirect_stdout(StringIO()),
        ):
            self.assertEqual(dispatch(["install", "shdi", "shaddai"], self.commands), 0)
            clone, build = execute.call_args_list
            self.assertEqual(Path(clone.args[0][-2]), Path(directory) / "yhwh-shaddai")
            self.assertEqual(build.kwargs["cwd"], Path(directory) / "yhwh/src/yhwh-shaddai")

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
