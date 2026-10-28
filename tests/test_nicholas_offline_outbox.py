"""Offline NPCore outbox keeps unsent records and requires confirmation to discard."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock


TREE = ast.parse((Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8"))
FUNCTIONS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}
OUTBOX = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
              and n.name == "NicholasOfflineQueueDialog")
APP = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")


class Confirm:
    class StandardButton:
        Yes = 1
        No = 0


def extracted(name, globals_):
    node = next(n for n in OUTBOX.body if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                 "<outbox-dialog>", "exec"), globals_)
    return globals_[name]


class OfflineOutboxTests(unittest.TestCase):
    def setUp(self):
        ns = {}
        node = FUNCTIONS["pending_capture_rows"]
        exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                     "<pending-capture-rows>", "exec"), ns)
        self.filter = ns["pending_capture_rows"]
        self.entries = [
            {"rid": "record-001", "text": "Позвонить в цех", "mode": "auto"},
            {"rid": "record-002", "text": "Заметка о собрании", "mode": "note"},
        ]
        self.app = SimpleNamespace(
            state={"capture_queue": list(self.entries)},
            rem=SimpleNamespace(connected=True, _busy=set()),
            flush_captures=Mock(),
        )
        self.selected = SimpleNamespace(data=lambda role: "record-001")
        self.dialog = SimpleNamespace(app=self.app,
                                      items=SimpleNamespace(currentItem=lambda: self.selected),
                                      status=SimpleNamespace(setText=Mock()),
                                      refresh_items=Mock())

    def test_filters_malformed_entries_and_preserves_order(self):
        entries = [None, {}, {"rid": "", "text": "invalid"}, {"rid": "1234", "text": ""}]
        self.assertEqual(self.filter(entries + self.entries),
                         [{"rid": "record-001", "text": "Позвонить в цех", "mode": "auto"},
                          {"rid": "record-002", "text": "Заметка о собрании", "mode": "note"}])
        self.assertEqual(self.filter("not-list"), [])
        self.assertEqual(len(self.filter(self.entries * 40)), 20)

    def test_user_must_confirm_before_delete(self):
        store = Mock()
        ns = {"pending_capture_rows": self.filter,
              "russian_question": Mock(return_value=Confirm.StandardButton.No),
              "QMessageBox": Confirm,
              "Qt": SimpleNamespace(ItemDataRole=SimpleNamespace(UserRole=32)),
              "save_state": store}
        remove = extracted("remove_selected", ns)
        remove(self.dialog)
        self.assertEqual(self.app.state["capture_queue"], self.entries)
        store.assert_not_called()
        self.dialog.status.setText.assert_called_with("Удаление отменено, запись сохранена.")
        ns["russian_question"].return_value = Confirm.StandardButton.Yes
        remove(self.dialog)
        self.assertEqual([x["rid"] for x in self.app.state["capture_queue"]],
                         ["record-002"])
        store.assert_called_once_with(self.app.state)
        self.dialog.refresh_items.assert_called_once()

    def test_busy_upload_prevents_deletion_after_confirmation(self):
        self.app.rem._busy.add("quick:123")
        ns = {"pending_capture_rows": self.filter,
              "russian_question": Mock(return_value=Confirm.StandardButton.Yes),
              "QMessageBox": Confirm,
              "Qt": SimpleNamespace(ItemDataRole=SimpleNamespace(UserRole=32)),
              "save_state": Mock()}
        extracted("remove_selected", ns)(self.dialog)
        self.assertEqual(self.app.state["capture_queue"], self.entries)
        ns["save_state"].assert_not_called()

    def test_retry_does_not_claim_success_or_lose_queue(self):
        method = extracted("retry", {})
        self.app.rem.connected = False
        method(self.dialog)
        self.app.flush_captures.assert_not_called()
        self.assertEqual(self.app.state["capture_queue"], self.entries)
        self.app.rem.connected = True
        self.app.flush_captures.side_effect = lambda: self.app.rem._busy.add("quick:123")
        method(self.dialog)
        self.app.flush_captures.assert_called_once()
        self.assertEqual(self.app.state["capture_queue"], self.entries)
        self.dialog.status.setText.assert_called_with(
            "Отправка началась. Запись исчезнет из очереди после ответа NPCore.")

    def test_menu_and_actions_present(self):
        code = ast.unparse(OUTBOX)
        for label in ("Попробовать отправить", "Удалить отложенную запись",
                      "Обновить список", "Закрыть"):
            self.assertIn(label, code)
        menu = ast.unparse(next(n for n in APP.body if isinstance(n, ast.FunctionDef)
                                and n.name == "build_menu"))
        self.assertIn("Отложенные записи…", menu)
        self.assertIn("self.show_offline_queue", menu)
        self.assertNotIn("subprocess", code)


if __name__ == "__main__":
    unittest.main()
