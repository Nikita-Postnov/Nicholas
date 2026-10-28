"""Diagnostics report is useful offline and never discloses paired NPCore credentials."""
import ast
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest


TREE = ast.parse((Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8"))
METHODS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}
APP = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
DIALOG = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
              and n.name == "NicholasDiagnosticsDialog")


class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.file = self.folder / "Nicholas.py"
        self.file.write_text("source", encoding="utf-8")
        namespace = {
            "time": SimpleNamespace(time=lambda: 2000.0),
            "sys": sys,
            "SCRIPT_PATH": self.file,
            "ROOT": self.folder,
            "IS_WIN": True,
            "wake_assets_present": lambda: True,
        }
        exec(compile(ast.fix_missing_locations(ast.Module(
            body=[METHODS["nicholas_diagnostic_lines"]], type_ignores=[])),
            "<nicholas-diagnostics>", "exec"), namespace)
        self.report = namespace["nicholas_diagnostic_lines"]
        self.app = SimpleNamespace(
            rem=SimpleNamespace(connected=True, link=("https://private.example", "SECRET_TOKEN"),
                                status="ok", last_ok=1800.0, last_error="Bearer SECRET_TOKEN"),
            wake=SimpleNamespace(installing=False, failed=False, paused=False),
            hotkey=SimpleNamespace(ok=True),
            state={"wake_by_name": True, "hotkey": True},
            _github_update_busy=False,
        )

    def rows(self):
        return dict(self.report(self.app, now=2000.0))

    def test_ready_components_and_no_secret_leak(self):
        rows = self.rows()
        self.assertEqual(rows["NPCore"], "Соединение установлено")
        self.assertEqual(rows["Последний успешный ответ NPCore"], "200 с назад")
        self.assertEqual(rows["Активация по имени"], "Включена")
        self.assertEqual(rows["Горячая клавиша"], "Зарегистрирована")
        self.assertIn("подключении NPCore", rows["Обновление Nicholas"])
        out = "\n".join(f"{key}: {value}" for key, value in rows.items())
        for forbidden in ("SECRET_TOKEN", "private.example", "Bearer", str(self.folder),
                          "nicholas.json", "npcore_link.json"):
            self.assertNotIn(forbidden, out)

    def test_disconnected_is_explicit_not_mistaken_for_online(self):
        self.app.rem.connected = False
        self.app.rem.status = "ok"
        self.app.rem.last_ok = 0
        rows = self.rows()
        self.assertEqual(rows["NPCore"], "Не подключён")
        self.assertIn("Нужно подключение", rows["Обновление Nicholas"])
        self.assertIn("Нет успешного ответа", rows["Последний успешный ответ NPCore"])

    def test_paused_voice_and_retry_or_model_failure(self):
        self.app.wake.paused = True
        self.assertIn("На паузе", self.rows()["Активация по имени"])
        self.app.wake.failed = True
        self.assertIn("Приостановлена", self.rows()["Активация по имени"])
        self.app.state["wake_by_name"] = False
        self.assertEqual(self.rows()["Активация по имени"], "Отключена пользователем")

    def test_update_failure_report_is_flag_only_no_private_contents(self):
        (self.folder / "Nicholas-update-error.txt").write_text("SECRET_TOKEN credential dump")
        rows = self.rows()
        self.assertEqual(rows["Предыдущая ошибка обновления"], "Есть локальный отчёт")
        self.assertNotIn("SECRET_TOKEN", str(rows))

    def test_dialog_and_settings_menu_are_wired(self):
        menu = next(n for n in APP.body if isinstance(n, ast.FunctionDef)
                    and n.name == "build_menu")
        self.assertIn('Диагностика Николаса…', ast.unparse(menu))
        opener = next(n for n in APP.body if isinstance(n, ast.FunctionDef)
                      and n.name == "show_diagnostics")
        self.assertIn("NicholasDiagnosticsDialog(self).exec()", ast.unparse(opener))
        source = ast.unparse(DIALOG)
        for text in ("Обновить", "Скопировать отчёт", "Закрыть",
                     "nicholas_diagnostic_lines(self.app)"):
            self.assertIn(text, source)
        constructor = next(n for n in DIALOG.body if isinstance(n, ast.FunctionDef)
                           and n.name == "__init__")
        self.assertNotIn("http_json(", ast.unparse(constructor))
        self.assertNotIn("self.app.rem.link", ast.unparse(constructor))
        network = next(n for n in DIALOG.body if isinstance(n, ast.FunctionDef)
                       and n.name == "check_network")
        self.assertIn("http_json(", ast.unparse(network))
        self.assertIn("_start_probe", ast.unparse(network))


if __name__ == "__main__":
    unittest.main()
