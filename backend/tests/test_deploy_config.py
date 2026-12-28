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
        """Redirects use the request scheme and host, not the listen port."""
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

    def test_local_compose_keeps_localhost(self):
        """The local compose still allows the local frontend origin."""
        local = (ROOT / "docker-compose.local.yml").read_text()
        self.assertIn("ALLOWED_ORIGINS: http://localhost:3500", local)


if __name__ == "__main__":
    unittest.main()
