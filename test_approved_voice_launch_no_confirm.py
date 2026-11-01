import ast
import ntpath
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
app_class = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
run = next(n for n in app_class.body if isinstance(n, ast.FunctionDef)
           and n.name == "run_allowed_program_command")


class MockPath:
    def __init__(self, name):
        self.name = name
        self.parent = "C:\\Apps"
    def __str__(self):
        return self.name
    def is_file(self):
        return True
    def is_symlink(self):
        return False


class ApprovedVoiceLaunchTests(unittest.TestCase):
    def setUp(self):
        self.launch = Mock()
        self.confirm = Mock(return_value=1)
        self.schedule = Mock()
        class Msg:
            class StandardButton:
                Yes = 1
                No = 0
        ns = {"re": re, "ntpath": ntpath, "Path": MockPath, "IS_WIN": True,
              "QMessageBox": Msg, "russian_question": self.confirm,
              "subprocess": SimpleNamespace(Popen=self.launch), "CREATE_NO_WINDOW": 0x08000000,
              "QTimer": SimpleNamespace(singleShot=self.schedule),
              "RUNTIME_DIR": Path("C:/Launcher/Runtime")}
        selected = [functions[x] for x in ("normalize_allowed_programs", "allowed_program_for_phrase", "allowed_program_focus_for_phrase", "approved_program_launch_argv")]
        exec(compile(ast.Module(body=selected + [run], type_ignores=[]), "approved_voice", "exec"), ns)
        self.run = ns["run_allowed_program_command"]
        self.app = SimpleNamespace(state={"allowed_programs": [
            {"name": "Google", "path": "C:\\Apps\\chrome.exe"}]})
        self.dialog = SimpleNamespace(status=Mock(), transcript=Mock(), edit=Mock(),
                                      _task_focus=None, hide=Mock(), _resume_voice=Mock())

    def test_voice_approved_program_launches_without_confirmation(self):
        result = self.run(self.app, "Открой Google", self.dialog, is_voice=True)
        self.assertEqual(result, "Запустил «Google».")
        self.confirm.assert_not_called()
        self.launch.assert_called_once_with(["C:\\Apps\\chrome.exe"], shell=False,
                                            cwd="C:\\Apps", close_fds=True,
                                            creationflags=0x08000000)
        self.schedule.assert_called_once_with(0, self.dialog.hide)

    def test_typed_launch_still_requires_confirmation(self):
        result = self.run(self.app, "Открой Google", self.dialog)
        self.assertEqual(result, "Запустил «Google».")
        self.confirm.assert_called_once()
        self.schedule.assert_not_called()

    def test_unauthorized_program_does_not_launch(self):
        self.assertIsNone(self.run(self.app, "Открой Notepad++", self.dialog, is_voice=True))
        self.launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
