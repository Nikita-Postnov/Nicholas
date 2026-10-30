import ast
import logging
import os
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
TREE = ast.parse(SOURCE)


def read_function(name, script):
    node = next(
        item for item in TREE.body
        if isinstance(item, ast.FunctionDef) and item.name == name
    )
    context = {
        "SCRIPT_PATH": script,
        "os": os,
        "re": re,
        "log": logging.getLogger("nicholas-update-test"),
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), "Nicholas.py", "exec"), context)
    return context[name]


class NicholasUpdateAcknowledgementTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.script = Path(self.temporary.name) / "Nicholas.py"
        self.script.write_text("print('running')", encoding="utf-8")
        self.token = "a" * 32
        self.marker = self.script.with_name(".Nicholas-update-ready-" + self.token)
        self.staging = self.marker.with_name(self.marker.name + ".tmp")
        self.acknowledge = read_function("acknowledge_nicholas_update", self.script)
        self.server = SimpleNamespace(isListening=lambda: True)
        self.app = SimpleNamespace(_quitting=False)

    def test_marker_is_published_atomically_after_token_is_fully_written(self):
        real_fsync, real_replace = os.fsync, os.replace
        events = []

        def check_fsync(fd):
            self.assertFalse(self.marker.exists(), "marker visible before data was flushed")
            self.assertTrue(self.staging.is_file())
            self.assertEqual(self.staging.read_text(encoding="ascii"), self.token)
            events.append("fsync")
            return real_fsync(fd)

        def check_replace(source, destination):
            self.assertEqual(Path(source), self.staging)
            self.assertEqual(Path(destination), self.marker)
            self.assertFalse(self.marker.exists(), "marker exists before atomic replace")
            self.assertEqual(self.staging.read_text(encoding="ascii"), self.token)
            events.append("replace")
            return real_replace(source, destination)

        with patch.object(os, "fsync", side_effect=check_fsync), \
                patch.object(os, "replace", side_effect=check_replace):
            self.acknowledge(self.token, self.server, self.app)

        self.assertEqual(events, ["fsync", "replace"])
        self.assertEqual(self.marker.read_text(encoding="ascii"), self.token)
        self.assertFalse(self.staging.exists())

    def test_no_marker_when_server_is_not_listening(self):
        self.acknowledge(self.token, SimpleNamespace(isListening=lambda: False), self.app)
        self.assertFalse(self.marker.exists())
        self.assertFalse(self.staging.exists())

    def test_no_marker_while_app_is_quitting(self):
        self.acknowledge(self.token, self.server, SimpleNamespace(_quitting=True))
        self.assertFalse(self.marker.exists())

    def test_invalid_token_cannot_create_ready_marker(self):
        for invalid in ("a", "", "not-a-token", "g" * 32, None):
            self.acknowledge(invalid, self.server, self.app)
        self.assertEqual(list(self.script.parent.glob(".Nicholas-update-ready-*")), [])

    def test_failed_publication_leaves_no_partial_marker_or_staging_file(self):
        with patch.object(os, "replace", side_effect=PermissionError("busy")):
            self.acknowledge(self.token, self.server, self.app)
        self.assertFalse(self.marker.exists())
        self.assertFalse(self.staging.exists())

    def test_ready_file_does_not_get_overwritten(self):
        self.marker.write_text("suspicious content", encoding="ascii")
        self.acknowledge(self.token, self.server, self.app)
        self.assertEqual(self.marker.read_text(encoding="ascii"), "suspicious content")
        self.assertFalse(self.staging.exists())

    def test_update_helper_still_requires_correct_token_and_running_child(self):
        helper = next(
            item.value.value for item in TREE.body
            if isinstance(item, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "NICHOLAS_UPDATE_HELPER"
                    for target in item.targets)
            and isinstance(item.value, ast.Constant)
        )
        self.assertIn('ready.read_text(encoding="ascii").strip() != token', helper)
        self.assertIn("if child.poll() is not None:", helper)
        self.assertIn("shutil.copy2(backup, target)", helper)


if __name__ == "__main__":
    unittest.main()
