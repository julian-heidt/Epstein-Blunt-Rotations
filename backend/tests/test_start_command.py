import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _start_command() -> str:
    """The shell line the backend image runs at container start."""
    for line in (ROOT / "backend" / "Dockerfile").read_text().splitlines():
        if line.startswith("CMD "):
            return json.loads(line[len("CMD ") :])[2]
    raise AssertionError("backend/Dockerfile has no CMD line")


def _fake_bin(directory: Path, name: str, body: str) -> None:
    path = directory / name
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _run_start(scraper_exit: int) -> subprocess.CompletedProcess:
    """Run the start line with a fake python (scraper) and a fake uvicorn."""
    with tempfile.TemporaryDirectory() as bin_dir:
        bin_path = Path(bin_dir)
        _fake_bin(bin_path, "python", f"exit {scraper_exit}")
        _fake_bin(bin_path, "uvicorn", "echo 'uvicorn started'")
        env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}")
        return subprocess.run(
            ["sh", "-c", _start_command()],
            capture_output=True,
            check=False,
            text=True,
            env=env,
            timeout=30,
        )


class StartCommandTest(unittest.TestCase):
    def test_api_starts_when_seed_fails(self):
        """A failed seed scrape logs a warning and the API still starts."""
        result = _run_start(scraper_exit=1)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("uvicorn started", result.stdout)
        self.assertIn("[WARN] Seed scrape failed", result.stderr)

    def test_api_starts_after_good_seed(self):
        """A successful seed starts the API without the warning."""
        result = _run_start(scraper_exit=0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("uvicorn started", result.stdout)
        self.assertNotIn("[WARN]", result.stderr)


if __name__ == "__main__":
    unittest.main()
