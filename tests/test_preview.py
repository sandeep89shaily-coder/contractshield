import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = (ROOT / "app.py").read_text(encoding="utf-8")

class PreviewTests(unittest.TestCase):
    def test_python_sources_parse(self):
        for path in ROOT.glob("*.py"):
            with self.subTest(path=path.name):
                ast.parse(path.read_text(encoding="utf-8"))

    def test_provider_configuration(self):
        self.assertIn('base_url="https://api.deepseek.com/anthropic"', APP)
        self.assertIn('os.environ.get("DEEPSEEK_API_KEY"', APP)
        self.assertNotIn('ANTHROPIC_API_KEY', APP)
        self.assertIn("deepseek-flash", APP)
        self.assertIn("deepseek-v4-pro", APP)

    def test_preview_gate_precedes_api_client(self):
        self.assertLess(APP.index("hmac.compare_digest"), APP.index("ai = anthropic.Anthropic"))
        self.assertLess(APP.index("synthetic or public non-confidential sample contracts"), APP.index("ai = anthropic.Anthropic"))

    def test_storage_initialized_before_privacy_queries(self):
        self.assertLess(APP.index("init_db()  # Initialize"), APP.index("expiring = matters_older_than"))

    def test_remote_ocr_disabled(self):
        node = next(n for n in ast.parse(APP).body if isinstance(n, ast.FunctionDef) and n.name == "_disabled_cloud_ocr")
        self.assertTrue(any(isinstance(n, ast.Raise) for n in node.body))
        self.assertFalse(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "create" for n in ast.walk(node)))

    def test_host_ocr_packages(self):
        packages = (ROOT / "packages.txt").read_text().splitlines()
        self.assertIn("tesseract-ocr", packages)
        self.assertIn("poppler-utils", packages)
