import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
DIALOG = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "NPCoreTasksDialog"
)


def method(name):
    return next(
        node for node in DIALOG.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class TasksDialogTests(unittest.TestCase):
    def test_dialog_preserves_qdialog_done_for_window_close(self):
        self.assertEqual(ast.unparse(DIALOG.bases[0]), "QDialog")
        method_names = {
            node.name for node in DIALOG.body if isinstance(node, ast.FunctionDef)
        }
        self.assertNotIn("done", method_names)
        self.assertIn("complete_selected_task", method_names)

    def test_button_uses_task_action_instead_of_qdialog_done(self):
        init = ast.unparse(method("__init__"))
        self.assertIn(
            "self.done_button.clicked.connect(self.complete_selected_task)",
            init,
        )
        self.assertNotIn("self.done_button.clicked.connect(self.done)", init)

    def test_task_completion_keeps_original_api_request(self):
        scope = {
            "Qt": SimpleNamespace(ItemDataRole=SimpleNamespace(UserRole=256)),
        }
        exec(
            compile(
                ast.Module(body=[method("complete_selected_task")], type_ignores=[]),
                "<task-completion>",
                "exec",
            ),
            scope,
        )

        sent = []
        updates = []
        item = SimpleNamespace(data=lambda role: 17)
        fake = SimpleNamespace(
            list=SimpleNamespace(currentItem=lambda: item),
            items=[{"id": 17, "done": False, "text": "Проверка"}],
            _submitted_done_id=None,
            _verify_done_id=None,
            status=SimpleNamespace(setText=updates.append),
            done_button=SimpleNamespace(setEnabled=lambda value: updates.append(value)),
            app=SimpleNamespace(companion=SimpleNamespace(done=sent.append)),
        )

        scope["complete_selected_task"](fake)

        self.assertEqual(sent, [17])
        self.assertEqual(fake._submitted_done_id, 17)
        self.assertIn(False, updates)
        self.assertIn("Отмечаю выполнение…", updates)

    def test_no_selected_task_does_not_submit(self):
        scope = {
            "Qt": SimpleNamespace(ItemDataRole=SimpleNamespace(UserRole=256)),
        }
        exec(
            compile(
                ast.Module(body=[method("complete_selected_task")], type_ignores=[]),
                "<task-completion>",
                "exec",
            ),
            scope,
        )
        sent = []
        status = []
        fake = SimpleNamespace(
            list=SimpleNamespace(currentItem=lambda: None),
            status=SimpleNamespace(setText=status.append),
            app=SimpleNamespace(companion=SimpleNamespace(done=sent.append)),
        )
        scope["complete_selected_task"](fake)
        self.assertEqual(sent, [])
        self.assertEqual(status[-1], "Выбери задачу из списка")


if __name__ == "__main__":
    unittest.main()
