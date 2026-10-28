import ast
import datetime as dt
import json
from pathlib import Path
import tempfile
import time
import unittest


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


class NicholasOwnerNameTests(unittest.TestCase):
    def test_name_prompt_not_in_menu(self):
        app = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                   and node.name == "NicholasApp")
        methods = {node.name: node for node in app.body if isinstance(node, ast.FunctionDef)}
        menu = ast.unparse(methods["build_menu"])
        self.assertNotIn("Как тебя зовут?", menu)
        self.assertNotIn("ask_name", methods)
        self.assertIn("Обновить с GitHub", menu)

    def test_existing_saved_name_is_normalized_to_nikita(self):
        load = next(node for node in TREE.body if isinstance(node, ast.FunctionDef)
                    and node.name == "load_state")
        defaults = next(node for node in TREE.body if isinstance(node, ast.Assign)
                        and any(isinstance(t, ast.Name) and t.id == "DEFAULT_STATE" for t in node.targets))
        default_state = ast.literal_eval(defaults.value)
        self.assertEqual(default_state["user_name"], "Никита")
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            (data_dir / "nicholas.json").write_text(
                json.dumps({"user_name": "Кто-то другой", "mood": 73.0},
                           ensure_ascii=False), encoding="utf-8",
            )
            scope = {
                "json": json, "dt": dt, "time": time,
                "DATA_DIR": data_dir, "DEFAULT_STATE": default_state,
            }
            exec(compile(ast.Module(body=[load], type_ignores=[]),
                         "<load_state>", "exec"), scope)
            state = scope["load_state"]()
            self.assertEqual(state["user_name"], "Никита")
            self.assertEqual(state["mood"], 73.0)


if __name__ == "__main__":
    unittest.main()
