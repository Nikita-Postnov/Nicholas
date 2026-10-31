import ast
import re
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig"))
dialog = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
method = next(n for n in dialog.body if isinstance(n, ast.FunctionDef)
              and n.name == "_is_voice_transcription_artifact")

def is_artifact(value):
    namespace = {"re": re}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])),
                 "Nicholas.py", "exec"), namespace)
    return namespace[method.name](None, value)

class WhisperArtifactTests(unittest.TestCase):
    def test_continuation_is_ignored(self):
        self.assertTrue(is_artifact("Продолжение следует..."))
        self.assertTrue(is_artifact("продолжение следует"))
    def test_real_commands_remain_allowed(self):
        for text in ("Закрой калькулятор", "Продолжи разговор", "Какие задачи на сегодня?"):
            self.assertFalse(is_artifact(text), text)

if __name__ == "__main__":
    unittest.main()
