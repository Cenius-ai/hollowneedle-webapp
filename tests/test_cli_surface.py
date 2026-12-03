"""Surface-level tests: the welcome screen, flag conflicts and the shipped demo.

Separate from test_hollowneedle.py so the CLI contract, the reference data and
the demo script each stay readable.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "hollowneedle.py"
DEMO = ROOT / "demo.sh"

sys.path.insert(0, str(ROOT))
import hollowneedle  # noqa: E402  (import path is set up just above)


class IsolatedDataCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name) / "data"

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["HOLLOWNEEDLE_HOME"] = str(self.home)
        env.pop("PYTHONPATH", None)
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(ROOT),
            timeout=60,
        )


class WelcomeTests(IsolatedDataCase):
    def test_welcome_says_the_log_is_empty(self) -> None:
        result = self.run_cli()
        self.assertEqual(result.returncode, 0)
        self.assertIn("HOLLOWNEEDLE", result.stdout)
        self.assertIn("swatch log: empty", result.stdout)
        self.assertIn("swatch list", result.stdout)

    def test_welcome_reports_how_many_swatches_are_saved(self) -> None:
        self.run_cli("swatch", "add", "--weight", "dk", "--needle", "4.0", "--sts", "22")
        self.run_cli("swatch", "add", "--weight", "bulky", "--needle", "6.5", "--sts", "14")
        result = self.run_cli()
        self.assertEqual(result.returncode, 0)
        self.assertIn("swatch log: 2 saved", result.stdout)
        for line in result.stdout.splitlines():
            self.assertLessEqual(len(line), hollowneedle.MAX_LINE_WIDTH, line)

    def test_welcome_survives_a_corrupt_log_and_points_at_the_fix(self) -> None:
        self.home.mkdir(parents=True)
        (self.home / "swatches.json").write_text("not json", encoding="utf-8")
        result = self.run_cli()
        self.assertEqual(result.returncode, 0)  # the welcome screen never fails
        self.assertIn("cannot be read", result.stdout)
        self.assertIn("swatch list", result.stdout)
        self.assertNotIn("Traceback", result.stdout)


class FlagConflictTests(IsolatedDataCase):
    def test_matrix_rejects_both_lookups_at_once(self) -> None:
        result = self.run_cli("matrix", "--needle", "4.0", "--weight", "worsted")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not both", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)


class DemoTests(unittest.TestCase):
    """demo.sh is the recorded, non-interactive walkthrough -- it must exit 0."""

    @unittest.skipIf(shutil.which("bash") is None, "bash is not available")
    def test_demo_script_runs_end_to_end_and_exits_zero(self) -> None:
        env = dict(os.environ)
        env.pop("HOLLOWNEEDLE_HOME", None)  # the demo makes its own temp directory
        env.pop("PYTHONPATH", None)
        result = subprocess.run(
            ["bash", str(DEMO)],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(ROOT),
            timeout=180,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("demo complete.", result.stdout)
        self.assertIn("HOLLOWNEEDLE / NEEDLE COMPATIBILITY", result.stdout)
        self.assertIn("HOLLOWNEEDLE / YARDAGE ESTIMATE", result.stdout)
        self.assertIn("HOLLOWNEEDLE / SWATCH SAVED", result.stdout)
        self.assertIn("HOLLOWNEEDLE / SWATCH LOG", result.stdout)
        self.assertIn("[exit 1]", result.stdout)  # the deliberate error paths
        self.assertNotIn("Traceback", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
