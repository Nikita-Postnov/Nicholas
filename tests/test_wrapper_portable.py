import unittest
from pathlib import Path


BASE = Path(__file__).resolve().parents[1]


class PortableWrapperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wrapper = (BASE / "portable" / "run_portable_builder.ps1").read_text(encoding="utf-8-sig")
        cls.bat = (BASE / "Build_Nicholas_Portable.bat").read_text(encoding="utf-8")

    def test_wrapper_supports_separate_source_and_runtime(self):
        self.assertIn("--nicholas", self.wrapper)
        self.assertIn("--launcher-root", self.wrapper)
        self.assertIn("Join-Path $source 'Nicholas.py'", self.wrapper)
        self.assertIn("Split-Path -Parent $runtime", self.wrapper)

    def test_wrapper_search_bounded_and_runtime_prompt(self):
        self.assertIn("$checked -lt 1200", self.wrapper)
        self.assertIn("$item.Depth -ge 4", self.wrapper)
        self.assertIn("Enter the path to your EXISTING Runtime folder", self.wrapper)
        self.assertIn("$runtime = Join-Path $manual 'Runtime'", self.wrapper)

    def test_wrapper_checks_local_pythonw(self):
        self.assertIn("'pythonw.exe'", self.wrapper)
        self.assertIn("Cannot package Nicholas: no complete Windows Runtime", self.wrapper)
        self.assertIn("Archive already exists, will not overwrite", self.wrapper)

    def test_bat_calls_wrapper_next_to_itself(self):
        self.assertIn("%SOURCE%portable\\run_portable_builder.ps1", self.bat)


if __name__ == "__main__":
    unittest.main()
