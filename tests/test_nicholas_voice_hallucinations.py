import ast
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class VoiceHallucinationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tree = ast.parse((ROOT / "Nicholas.py").read_text(encoding="utf-8-sig"))
        cls_ = next(node for node in tree.body if isinstance(node, ast.ClassDef) and
                    any(isinstance(child, ast.FunctionDef) and child.name == "_is_voice_transcription_artifact"
                        for child in node.body))
        method = next(child for child in cls_.body if isinstance(child, ast.FunctionDef)
                      and child.name == "_is_voice_transcription_artifact")
        cls.voice_result = next(child for child in cls_.body if isinstance(child, ast.FunctionDef)
                                and child.name == "voice_result")
        namespace = {"re": re}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])),
                     str(ROOT / "Nicholas.py"), "exec"), namespace)
        cls.detect = staticmethod(namespace["_is_voice_transcription_artifact"])

    def test_rejects_common_subtitle_hallucinations(self):
        for phrase in ("Субтитры сделал DimaTorzok", "Субтитры подготовила Мария",
                       "Перевод и субтитры выполнены"):
            with self.subTest(phrase=phrase):
                self.assertTrue(self.detect(None, phrase))

    def test_keeps_real_commands_and_questions(self):
        for phrase in ("Николас, открой калькулятор", "Покажи задачи на завтра",
                       "Кто сделал субтитры к фильму?"):
            with self.subTest(phrase=phrase):
                self.assertFalse(self.detect(None, phrase))

    def test_filter_precedes_command_execution(self):
        lines = [ast.unparse(node) for node in self.voice_result.body]
        guard = next(i for i, line in enumerate(lines)
                     if line.startswith("if self._is_voice_transcription_artifact(text):"))
        command = next(i for i, line in enumerate(lines)
                       if "_handle_pc_command(text" in line)
        self.assertLess(guard, command)


if __name__ == "__main__":
    unittest.main()
