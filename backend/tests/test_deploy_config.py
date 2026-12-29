import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSP_EXTRA = (
    "base-uri 'none'; object-src 'none'; form-action 'self'; frame-ancestors 'none';"
)


class NginxConfigTest(unittest.TestCase):
    def setUp(self):
        self.conf = (ROOT / "frontend" / "nginx.conf").read_text()

    def test_server_tokens_off(self):
        """The nginx version stays out of Server headers and error pages."""
        self.assertIn("server_tokens off;", self.conf)

    def test_absolute_redirect_off(self):
        """Redirects are relative, so the listen port never reaches Location."""
        self.assertIn("absolute_redirect off;", self.conf)

    def test_csp_extra_in_both_blocks(self):
        """Both the page and the assets block carry the extra CSP rules."""
        csp_lines = [
            line for line in self.conf.splitlines() if "Content-Security-Policy" in line
        ]
        self.assertEqual(len(csp_lines), 2)
        for line in csp_lines:
            self.assertIn(CSP_EXTRA, line)


class ProductionCorsDefaultTest(unittest.TestCase):
    def test_prod_default_is_public_origin_only(self):
        """Production allows the public origin and no localhost by default."""
        compose = (ROOT / "docker-compose.yml").read_text()
        match = re.search(r"ALLOWED_ORIGINS: \$\{ALLOWED_ORIGINS:-([^}]*)\}", compose)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "https://evilblunts.org")


class NginxDocsPathsTest(unittest.TestCase):
    def setUp(self):
        self.conf = (ROOT / "frontend" / "nginx.conf").read_text()

    def test_docs_paths_return_404(self):
        """/openapi.json, /docs and /redoc get a 404 and not the SPA page."""
        self.assertIn("location = /openapi.json {", self.conf)
        self.assertIn("location ~ ^/(docs|redoc)(/|$) {", self.conf)
        self.assertEqual(self.conf.count("return 404;"), 2)


class CodeqlWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.workflow = (ROOT / ".github" / "workflows" / "codeql.yml").read_text()

    def test_codeql_scans_python_and_javascript(self):
        """The CodeQL matrix covers the backend and the frontend."""
        self.assertIn("language: [python, javascript-typescript]", self.workflow)

    def test_codeql_actions_pinned_to_sha(self):
        """Every action in the CodeQL job is pinned to a full commit SHA."""
        uses = [
            line.split("uses:", 1)[1].strip()
            for line in self.workflow.splitlines()
            if "uses:" in line
        ]
        self.assertEqual(len(uses), 3)
        for ref in uses:
            self.assertRegex(ref, r"@[0-9a-f]{40} # v\d+")


if __name__ == "__main__":
    unittest.main()
