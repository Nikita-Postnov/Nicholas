import ast
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


SOURCE = Path(__file__).resolve().parents[1] / "Nicholas.py"


def isolated_commands():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"), filename=str(SOURCE))
    names = {"WINDOWS_PC_PHRASES", "WINDOWS_PC_TITLES", "WINDOWS_FOCUS_APPS"}
    methods = {"parse_windows_pc_command", "select_windows_target", "execute_windows_pc_command"}
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in names for target in node.targets
        ):
            nodes.append(node)
        if isinstance(node, ast.FunctionDef) and node.name in methods:
            nodes.append(node)
    namespace = {
        "re": re,
        "frozenset": frozenset,
        "IS_WIN": True,
        "CREATE_NO_WINDOW": 0,
        "normalize_voice_aliases": lambda aliases: aliases,
        "ctypes": SimpleNamespace(windll=SimpleNamespace(user32=object())),
    }
    module = ast.Module(body=nodes, type_ignores=[])
    ast.fix_missing_locations(module)
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace


class TerminalVoiceCommandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.commands = isolated_commands()

    def test_switch_is_a_local_windows_action(self):
        parse = self.commands["parse_windows_pc_command"]
        for phrase in (
            "Переключи на командную строку",
            "Николас, переключись на командную строку!",
            "переключись в терминал",
            "переключись на cmd",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase), "focus_terminal")

    def test_open_is_a_fixed_builtin_action(self):
        parse = self.commands["parse_windows_pc_command"]
        for phrase in ("открой командную строку", "запусти cmd", "открой терминал"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase), "terminal")

    def test_arbitrary_shell_instructions_never_match(self):
        parse = self.commands["parse_windows_pc_command"]
        for phrase in (
            "открой командную строку и выполни dir",
            "переключи на командную строку и удали файлы",
            "выполни powershell -command Get-Process",
            "что такое командная строка",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(parse(phrase))

    def make_environment(self, candidates):
        p = Mock()
        p.CREATE_NEW_CONSOLE = 16
        focus = Mock(return_value=True)
        commands = dict(self.commands)
        commands.update({
            "subprocess": p,
            "available_windows_targets": Mock(return_value=candidates),
            "bring_window_to_foreground": focus,
        })
        method = self.commands["execute_windows_pc_command"]
        return method, commands, p, focus

    def test_existing_terminal_is_focused_without_launching_new_one(self):
        method, namespace, proc, focus = self.make_environment([
            (101, "fake.exe", "Командная строка"),
            (202, "windowsterminal.exe", "Windows Terminal"),
        ])
        result = method.__class__(method.__code__, namespace)("focus_terminal")
        self.assertEqual(result, "Переключился на окно терминала")
        focus.assert_called_once_with(202)
        proc.Popen.assert_not_called()

    def test_missing_terminal_opens_cmd_without_arbitrary_arguments(self):
        method, namespace, proc, focus = self.make_environment([])
        result = method.__class__(method.__code__, namespace)("focus_terminal")
        self.assertEqual(result, "Открыл командную строку")
        proc.Popen.assert_called_once_with(
            ["cmd.exe"], shell=False, close_fds=True, creationflags=16
        )
        focus.assert_not_called()

    def test_open_terminal_starts_only_cmd(self):
        method, namespace, proc, focus = self.make_environment([])
        result = method.__class__(method.__code__, namespace)("terminal")
        self.assertEqual(result, "Открыл командную строку")
        proc.Popen.assert_called_once_with(
            ["cmd.exe"], shell=False, close_fds=True, creationflags=16
        )
        focus.assert_not_called()


if __name__ == "__main__":
    unittest.main()
