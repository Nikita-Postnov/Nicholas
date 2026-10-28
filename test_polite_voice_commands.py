import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8"))
PARSER = next(node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name == "parse_windows_pc_command")


class PoliteVoiceCommandsTests(unittest.TestCase):
    def test_new_polite_prefixes_preserve_allowlist(self):
        source = ast.unparse(PARSER)
        self.assertIn("будь добра", source)
        self.assertIn("WINDOWS_PC_PHRASES.items()", source)
        self.assertIn("if phrase in variants", source)
        self.assertIn("return None", source)

    def test_no_substring_or_compound_command_matching(self):
        source = ast.unparse(PARSER)
        self.assertNotIn("eval(", source)
        self.assertNotIn("subprocess", source)
        self.assertNotIn("phrase.startswith(variant)", source)


if __name__ == "__main__":
    unittest.main()
