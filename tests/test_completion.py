from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from yhwh.cli import dispatch


class CompletionTests(unittest.TestCase):
    def complete(self, *words, current=""):
        output = StringIO()
        commands = {
            "el": Path("/bin/yhwh-el"),
            "desktop": Path("/bin/yhwh-desktop"),
            "baal": Path("/bin/yhwh-baal"),
            "custom": Path("/bin/yhwh-custom"),
        }
        with redirect_stdout(output):
            dispatch(["_complete", "--shell", "--current", current, *words], commands)
        return set(output.getvalue().splitlines())

    def test_top_level_lists_canonical_commands(self):
        suggestions = self.complete()
        self.assertTrue({"value\tcd", "value\tconfig", "value\tcustom", "value\tel",
                         "value\tshdi", "value\tshaddai"} <= suggestions)
        self.assertFalse({"value\tbaal", "value\tdesktop", "value\t@-set"} & suggestions)
        self.assertEqual(self.complete(current="-"), {"value\t-h", "value\t--help", "value\t--version"})

    def test_open_separates_interface_and_path_completion(self):
        suggestions = self.complete("open")
        self.assertIn("value\tel", suggestions)
        self.assertIn("value\twnix", suggestions)
        self.assertNotIn("file\t", suggestions)
        self.assertNotIn("value\tdesktop", suggestions)
        self.assertEqual(self.complete("open", current="./"), {"file\t"})
        self.assertEqual(self.complete("open", "--"), {"file\t"})
        self.assertEqual(self.complete("open", "el"), {"file\t"})

    def test_cd_completes_one_directory_with_optional_all_flag(self):
        self.assertEqual(self.complete("cd"), {"directory\t", "directory-key\t"})
        self.assertEqual(self.complete("cd", "--all"), self.complete("cd"))
        self.assertEqual(self.complete("cd", "somewhere"), set())
        self.assertIn("value\t--all", self.complete("cd", "somewhere", current="-"))

    def test_config_completes_native_interfaces(self):
        suggestions = self.complete("config", "default-interface")
        self.assertTrue({"value\t--unset", "value\tcustom", "value\tel"} <= suggestions)
        self.assertFalse({"value\tadam", "value\tdesktop", "value\tos"} & suggestions)

    def test_bash_completion_install_preserves_existing_startup(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", {"XDG_DATA_HOME": directory}):
            with redirect_stdout(StringIO()):
                dispatch(["completion", "--install", "bash"], {})
                startup = Path(directory) / "bash-completion" / "startup" / "yhwh.bash"
                self.assertIn("--with-dirs", startup.read_text())
                startup.write_text("# custom startup\n")
                dispatch(["completion", "--install", "bash"], {})
            self.assertEqual(startup.read_text(), "# custom startup\n")
