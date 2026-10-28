"""Проверка мастера сдачи рабочего ПК и сохранности меню Николаса."""
import ast
from pathlib import Path
import unittest


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
CLASSES = {n.name: n for n in TREE.body if isinstance(n, ast.ClassDef)}
APP = CLASSES["NicholasApp"]
WIZARD = CLASSES["WorkstationHandoverDialog"]


def method(node, name):
    return next(n for n in node.body if isinstance(n, ast.FunctionDef) and n.name == name)


class WorkstationHandoverTests(unittest.TestCase):
    def test_settings_menu_contains_handover_entry_no_voice_command(self):
        menu = ast.unparse(method(APP, "build_menu"))
        self.assertIn("settings.addAction('Подготовка ПК к сдаче', self.open_workstation_handover)", menu)
        self.assertNotIn("actions.addAction('Подготовка ПК к сдаче'", menu)
        self.assertIn("settings.addMenu('Поведение')", menu)
        self.assertIn("m.addMenu('NPCore')", menu)
        self.assertIn("Обновить с GitHub", menu)
        parser = next(n for n in TREE.body
                      if isinstance(n, ast.FunctionDef) and n.name == "parse_windows_pc_command")
        self.assertNotIn("сдаче", ast.unparse(parser))
        self.assertNotIn("очисти компьютер", SOURCE)

    def test_wizard_is_available_from_menu_and_keeps_single_instance(self):
        code = ast.unparse(method(APP, "open_workstation_handover"))
        self.assertIn("WorkstationHandoverDialog(self)", code)
        self.assertIn("self._handover_dialog.show()", code)
        self.assertIn("self._handover_dialog.refresh_status()", code)
        self.assertIn("self._handover_dialog.raise_()", code)

    def test_checklist_is_manual_and_does_not_delete_files_or_reset_windows(self):
        code = ast.unparse(WIZARD)
        for forbidden in ("shutil.rmtree", "os.remove(", "unlink(", "rmdir(",
                          "format.com", "diskpart", "shutdown.exe", "Remove-Item",
                          "systemreset", "subprocess.run(", "subprocess.Popen("):
            self.assertNotIn(forbidden, code)
        self.assertIn("QCheckBox(label)", code)
        self.assertIn("Отключить активацию по имени", code)
        self.assertNotIn("setChecked(True)", code)
        self.assertIn("ничего не удаляет", code)
        self.assertIn("ИТ-", code)

    def test_npcore_unpair_requires_explicit_approval_no_bypass(self):
        code = ast.unparse(method(WIZARD, "disconnect_npcore"))
        self.assertIn("QMessageBox.question(", code)
        self.assertIn("QMessageBox.StandardButton.No", code)
        self.assertIn("if answer != QMessageBox.StandardButton.Yes:", code)
        self.assertLess(code.index("if answer != QMessageBox.StandardButton.Yes:"),
                        code.index("self.app.rem.disconnect()"))
        self.assertIn("self.refresh_status()", code)
        self.assertNotIn("link_path().unlink", code)

    def test_voice_confirmation_renders_a_real_line_break(self):
        action = method(WIZARD, "disable_voice_activation")
        dialog = next(
            node for node in ast.walk(action)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "question"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "QMessageBox"
        )
        message = ast.literal_eval(dialog.args[2])
        self.assertIn("ПК?\nМодель останется", message)
        self.assertNotIn("\\n", message)

    def test_only_user_folders_and_nicholas_data_are_listed(self):
        code = ast.unparse(method(WIZARD, "__init__"))
        for name in ("Desktop", "Documents", "Downloads", "Pictures", "DATA_DIR", "NICHOLAS_VOICE_DIR"):
            self.assertIn(name, code)
        self.assertNotIn("os.walk(", code)
        self.assertNotIn("Path('C:/')", code)

    def test_handover_report_does_not_falsely_claim_windows_reset(self):
        items = next(n for n in TREE.body if isinstance(n, ast.Assign) and
                     any(isinstance(t, ast.Name) and t.id == "HANDOVER_ITEMS" for t in n.targets))
        entries = ast.literal_eval(items.value)
        self.assertGreaterEqual(len(entries), 6)
        namespace = {"HANDOVER_ITEMS": entries}
        func = next(n for n in TREE.body if isinstance(n, ast.FunctionDef)
                    and n.name == "handover_report")
        exec(compile(ast.fix_missing_locations(ast.Module(body=[func], type_ignores=[])),
                     "<handover_report>", "exec"), namespace)
        report = namespace["handover_report"]
        empty = report({}, connected=True)
        self.assertEqual(empty.count("[ ]"), len(entries))
        self.assertIn("NPCore: подключён", empty)
        self.assertIn("не подтверждает очистку Windows", empty)
        done = report({entries[0]: True}, connected=False)
        self.assertEqual(done.count("[x]"), 1)
        self.assertEqual(done.count("[ ]"), len(entries) - 1)
        self.assertIn("NPCore: локально отключён", done)

    def test_open_accounts_only_opens_windows_settings(self):
        method_code = ast.unparse(method(WIZARD, "open_accounts"))
        self.assertIn("os.startfile('ms-settings:emailandaccounts')", method_code)
        self.assertNotIn("os.system", method_code)


if __name__ == "__main__":
    unittest.main()
