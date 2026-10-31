import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
TREE = ast.parse(SOURCE)


def load():
    fn = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == "launcher_in_ancestry")
    env = {}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "Nicholas.py", "exec"), env)
    return env["launcher_in_ancestry"]


# explorer(10) → pythonw Choice.pyw(20) → python Nicholas.py(30)
TABLE = {
    10: (1, "explorer.exe"),
    20: (10, "pythonw.exe"),
    30: (20, "python.exe"),
    1: (0, "System"),
}
CTIME = {1: 1, 10: 100, 20: 200, 30: 300}.get


class CloseWithChoiceTests(unittest.TestCase):
    def test_choice_pyw_found_by_choice_pid(self):
        find = load()
        self.assertEqual(find(TABLE, 30, CTIME, choice_pid=20, start_ctime=300), (20, 200))

    def test_without_choice_pid_pythonw_is_not_mistaken_for_choice(self):
        find = load()
        self.assertIsNone(find(TABLE, 30, CTIME, choice_pid=0, start_ctime=300))

    def test_old_choice_exe_still_recognised(self):
        find = load()
        table = dict(TABLE)
        table[20] = (10, "Choice.exe")
        self.assertEqual(find(table, 30, CTIME, start_ctime=300), (20, 200))

    def test_found_through_intermediate_process(self):
        find = load()
        table = dict(TABLE)
        table[40] = (30, "cmd.exe")
        ctime = {1: 1, 10: 100, 20: 200, 30: 300, 40: 400}.get
        self.assertEqual(find(table, 40, ctime, choice_pid=20, start_ctime=400), (20, 200))

    def test_reused_pid_is_rejected(self):
        find = load()
        newer = {1: 1, 10: 100, 20: 999, 30: 300}.get
        self.assertIsNone(find(TABLE, 30, newer, choice_pid=20, start_ctime=300))

    def test_choice_pid_that_is_not_an_ancestor_is_ignored(self):
        find = load()
        table = dict(TABLE)
        table[50] = (10, "pythonw.exe")
        ctime = {1: 1, 10: 100, 20: 200, 30: 300, 50: 150}.get
        self.assertIsNone(find(table, 30, ctime, choice_pid=50, start_ctime=300))

    def test_startup_reads_choice_pid_and_attaches_watch(self):
        finder = SOURCE.split("def find_launcher_ancestor()", 1)[1].split("\ndef ", 1)[0]
        self.assertIn('os.environ.get("CHOICE_PID")', finder)
        self.assertIn("launcher_in_ancestry(", finder)
        self.assertIn("launcher_from_args(sys.argv[1:]) or find_launcher_ancestor()", SOURCE)
        self.assertIn("self.watch.gone.connect(self.quit)", SOURCE)


if __name__ == "__main__":
    unittest.main()
