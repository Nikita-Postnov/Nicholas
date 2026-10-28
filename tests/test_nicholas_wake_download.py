import ast
import hashlib
import io
from pathlib import Path
import tempfile
import time
import unittest
import urllib.request
from unittest.mock import patch


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
DOWNLOAD = next(node for node in TREE.body
                if isinstance(node, ast.FunctionDef) and node.name == "download_nicholas_wake_model")


class VoiceModelDownloadTests(unittest.TestCase):
    def setUp(self):
        self.content = b"verified voice model file"
        self.scope = {
            "Path": Path,
            "hashlib": hashlib,
            "urllib": __import__("urllib"),
            "time": time,
            "NICHOLAS_VOSK_SHA256": hashlib.sha256(self.content).hexdigest(),
            "NICHOLAS_VOSK_MIRRORS": (("primary", "https://primary.example/model.zip"),
                                    ("mirror", "https://mirror.example/model.zip")),
        }
        exec(compile(ast.Module(body=[DOWNLOAD], type_ignores=[]), "<wake-download>", "exec"),
             self.scope)
        self.fn = self.scope["download_nicholas_wake_model"]
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.archive = Path(self.dir.name) / "model.zip"

    def test_uses_primary_when_available(self):
        with patch.object(urllib.request, "urlopen", return_value=io.BytesIO(self.content)) as open_:
            self.assertEqual(self.fn(self.archive), "primary")
        self.assertEqual(open_.call_count, 1)
        self.assertEqual(self.archive.read_bytes(), self.content)

    def test_falls_back_after_disconnected_primary(self):
        responses = [ConnectionError("Remote end closed connection without response"),
                     ConnectionError("Remote end closed connection without response"),
                     io.BytesIO(self.content)]
        with patch.object(urllib.request, "urlopen", side_effect=responses) as open_, \
                patch.object(time, "sleep"):
            self.assertEqual(self.fn(self.archive), "mirror")
        self.assertEqual(open_.call_count, 3)
        self.assertEqual(self.archive.read_bytes(), self.content)

    def test_wrong_checksum_is_rejected_and_mirror_is_used(self):
        with patch.object(urllib.request, "urlopen", side_effect=[
                io.BytesIO(b"corrupt file"), io.BytesIO(b"corrupt file"),
                io.BytesIO(self.content)]), patch.object(time, "sleep"):
            self.assertEqual(self.fn(self.archive), "mirror")
        self.assertEqual(self.archive.read_bytes(), self.content)

    def test_failed_download_leaves_no_corrupt_archive(self):
        with patch.object(urllib.request, "urlopen", side_effect=OSError("connection reset")), \
                patch.object(time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "Не удалось скачать русскую модель"):
                self.fn(self.archive)
        self.assertFalse(self.archive.exists())

    def test_real_backup_and_checksum_are_pinned(self):
        self.assertIn("https://huggingface.co/rhasspy/vosk-models/resolve/", SOURCE)
        self.assertIn("961d5ff98a17f4aa6de69864d0aa71fa5bac682301d2b5d17a3f24c5c99a46d4", SOURCE)
        self.assertIn("download_nicholas_wake_model(archive)", SOURCE)


if __name__ == "__main__":
    unittest.main()
