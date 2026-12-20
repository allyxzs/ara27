"""Guard tests for ARA 27.

Settings/secrets are never imported. The download domain guard is
exercised with subprocess stubbed to explode if ever called, proving
invalid links are rejected before any external process runs.
"""
import ast
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "ara27"


def read(name):
    return (PKG / name).read_text(encoding="utf-8")


class _ExplodingSubprocess:
    @staticmethod
    def run(*args, **kwargs):
        raise AssertionError("subprocess must not run for rejected links")


def load_download():
    source = read("services.py")
    tree = ast.parse(source)
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "DOMAINS":
            nodes.append(node)
        if isinstance(node, ast.FunctionDef) and node.name == "download":
            nodes.append(node)
    ns = {
        "urlparse": urlparse,
        "tempfile": tempfile,
        "Path": Path,
        "sys": sys,
        "subprocess": _ExplodingSubprocess,
        "settings": SimpleNamespace(max_media_mb=16),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "services.py", "exec"), ns)
    return ns["download"], ns["DOMAINS"]


class DownloadGuardTests(unittest.TestCase):
    def setUp(self):
        self.download, self.domains = load_download()

    def test_non_https_rejected(self):
        with self.assertRaises(ValueError):
            self.download("yt", "mp3", "http://youtube.com/watch?v=x")

    def test_foreign_and_lookalike_hosts_rejected(self):
        for link in ("https://evil.example/watch", "https://youtube.com.evil.example/watch",
                     "https://notyoutube.com/watch", "https://tiktok.com/@x"):
            with self.assertRaises(ValueError, msg=link):
                self.download("yt", "mp3", link)

    def test_unknown_kind_rejected_before_subprocess(self):
        with self.assertRaises(ValueError):
            self.download("yt", "exe", "https://youtube.com/watch?v=x")

    def test_allowlist_shape(self):
        self.assertEqual(set(self.domains), {"yt", "tiktok", "twitter"})
        self.assertIn("youtu.be", self.domains["yt"])


class StructuralGuardTests(unittest.TestCase):
    def test_webhook_fails_closed_without_secret(self):
        source = read("app.py")
        self.assertIn("503", source)
        self.assertIn("hmac.compare_digest(signature, expected)", source)
        self.assertIn('"sha256=" + hmac.new(', source)

    def test_verify_token_compared_in_constant_time(self):
        source = read("app.py")
        self.assertIn("hmac.compare_digest(params.get(\"hub.verify_token\"", source)
        self.assertIn("403", source)

    def test_dedupe_and_parameterized_sql(self):
        store = read("store.py")
        self.assertIn("INSERT OR IGNORE INTO seen", store)
        self.assertNotIn("execute(f\"", store)
        self.assertNotIn("execute(f'", store)

    def test_sticker_cap_and_env_ignored(self):
        self.assertIn("100_000", read("services.py"))
        self.assertIn(".env", (ROOT / ".gitignore").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
