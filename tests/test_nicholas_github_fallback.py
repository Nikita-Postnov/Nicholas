"""Резервное обновление приватного Nicholas при недоступности NPCore."""
import ast
import base64
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
TREE = ast.parse((ROOT / "Nicholas.py").read_text(encoding="utf-8"))
FUNCS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}
APP = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
APP_FUNCS = {n.name: n for n in APP.body if isinstance(n, ast.FunctionDef)}
URL = "https://api.github.com/repos/Nikita-Postnov/Nicholas/contents/Nicholas.py?ref=main"


def get_source():
    return (b'APP_NAME = "Nicholas"\nclass NicholasApp(QObject):\n    pass\n'
            b'if __name__ == "__main__":\n    pass\n' + b'# filler\n' * 16000)


def github_context(reply):
    blob = get_source()
    digest = hashlib.sha1(b"blob " + str(len(blob)).encode("ascii") + b"\0" + blob).hexdigest()
    response = {"type": "file", "name": "Nicholas.py", "encoding": "base64",
                "content": base64.b64encode(blob).decode("ascii"), "sha": digest}
    if isinstance(reply, dict):
        response.update(reply)
    body = json.dumps(response).encode()
    reqs = []

    class FakeResponse:
        def __enter__(self):
            return self
        def __exit__(self, *_):
            pass
        def read(self, limit):
            assert limit == 2000001
            return body

    def urlopen(request, timeout):
        reqs.append((request, timeout))
        if isinstance(reply, Exception):
            raise reply
        return FakeResponse()
    ns = {
        "urllib": SimpleNamespace(request=SimpleNamespace(
            Request=urllib.request.Request, urlopen=urlopen),
            error=urllib.error),
        "json": json, "base64": base64, "hashlib": hashlib,
        "validate_nicholas_source": Mock(),
        "NICHOLAS_GITHUB_RELEASE_URL": URL,
    }
    exec(compile(ast.Module(body=[FUNCS["fetch_nicholas_update_via_github"]],
                            type_ignores=[]), "<github-fallback>", "exec"), ns)
    return ns["fetch_nicholas_update_via_github"], reqs, blob


class GitHubFallbackTests(unittest.TestCase):
    def test_private_repo_request_and_sha_validation(self):
        fetch, requests, blob = github_context(None)
        self.assertEqual(fetch("secret-test-token"), blob)
        request, timeout = requests[0]
        self.assertEqual(request.full_url, URL)
        self.assertEqual(request.get_header("Authorization"), "Bearer secret-test-token")
        self.assertEqual(timeout, 25)

    def test_public_repo_request_without_token(self):
        fetch, requests, blob = github_context(None)
        self.assertEqual(fetch(), blob)
        self.assertIsNone(requests[0][0].get_header("Authorization"))

    def test_tampered_content_rejected(self):
        fetch, _, _ = github_context({"sha": "0" * 40})
        with self.assertRaisesRegex(RuntimeError, "контрольная сумма"):
            fetch("secret-test-token")

    def test_does_not_leak_token_in_errors(self):
        error = urllib.error.HTTPError(URL, 404, "Not Found", {}, None)
        fetch, _, _ = github_context(error)
        with self.assertRaises(PermissionError) as raised:
            fetch("secret-test-token")
        self.assertNotIn("secret-test-token", str(raised.exception))

    def test_rejects_multiline_header_token(self):
        fetch, requests, _ = github_context(None)
        with self.assertRaises(ValueError):
            fetch("test\ninjection")
        self.assertFalse(requests)

    def test_worker_uses_fallback_and_saves_valid_token(self):
        emissions = []
        token = Mock()
        token.return_value = "from-windows"
        ns = {
            "fetch_nicholas_update_via_npcore": Mock(side_effect=RuntimeError("NPCore offline")),
            "fetch_nicholas_update_via_github": Mock(side_effect=[PermissionError(), b"new code"]),
            "load_nicholas_github_token": token,
            "save_nicholas_github_token": Mock(),
            "clear_nicholas_github_token": Mock(),
            "log": SimpleNamespace(warning=Mock()),
        }
        exec(compile(ast.Module(body=[APP_FUNCS["_github_update_worker"]],
                                type_ignores=[]), "<worker>", "exec"), ns)
        obj = SimpleNamespace(github_update_checked=SimpleNamespace(
            emit=lambda *args: emissions.append(args)))
        ns["_github_update_worker"](obj)
        self.assertEqual(emissions, [(b"new code", "")])
        self.assertEqual(obj._nicholas_update_source, "GitHub (прямое подключение, main)")
        self.assertEqual(ns["fetch_nicholas_update_via_github"].call_args_list, [call(), call("from-windows")])
        ns["save_nicholas_github_token"].assert_not_called()

    def test_worker_identifies_npcore_release_source(self):
        emissions = []
        ns = {
            "fetch_nicholas_update_via_npcore": Mock(return_value=b"new code"),
        }
        exec(compile(ast.Module(body=[APP_FUNCS["_github_update_worker"]],
                                type_ignores=[]), "<worker>", "exec"), ns)
        obj = SimpleNamespace(github_update_checked=SimpleNamespace(
            emit=lambda *args: emissions.append(args)))
        ns["_github_update_worker"](obj)
        self.assertEqual(emissions, [(b"new code", "")])
        self.assertEqual(obj._nicholas_update_source, "NPCore → GitHub (main)")

    def test_worker_public_fallback_without_token(self):
        emissions = []
        ns = {
            "fetch_nicholas_update_via_npcore": Mock(side_effect=RuntimeError("NPCore offline")),
            "fetch_nicholas_update_via_github": Mock(return_value=b"new code"),
            "load_nicholas_github_token": Mock(return_value=""),
        }
        exec(compile(ast.Module(body=[APP_FUNCS["_github_update_worker"]],
                                type_ignores=[]), "<worker>", "exec"), ns)
        obj = SimpleNamespace(github_update_checked=SimpleNamespace(
            emit=lambda *args: emissions.append(args)))
        ns["_github_update_worker"](obj)
        self.assertEqual(emissions, [(b"new code", "")])
        ns["fetch_nicholas_update_via_github"].assert_called_once_with()
        ns["load_nicholas_github_token"].assert_not_called()

    def test_worker_prompts_on_missing_token(self):
        emissions = []
        ns = {
            "fetch_nicholas_update_via_github": Mock(side_effect=PermissionError()),
            "fetch_nicholas_update_via_npcore": Mock(side_effect=RuntimeError("NPCore offline")),
            "load_nicholas_github_token": Mock(return_value=""),
        }
        exec(compile(ast.Module(body=[APP_FUNCS["_github_update_worker"]],
                                type_ignores=[]), "<worker>", "exec"), ns)
        obj = SimpleNamespace(github_update_checked=SimpleNamespace(
            emit=lambda *args: emissions.append(args)))
        ns["_github_update_worker"](obj)
        self.assertEqual(emissions, [(None, "GITHUB_TOKEN_REQUIRED:NPCore offline")])


if __name__ == "__main__":
    unittest.main()
