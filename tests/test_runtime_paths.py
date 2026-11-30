from contextlib import closing
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_DIR / "scripts" / "stock_watcher.py"
FIXTURE = SKILL_DIR / "fixtures" / "watchlist_cases.json"


class RuntimePathTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.cwd = Path(self.temporary_directory.name)

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.cwd,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_init_uses_working_directory(self):
        result = self.run_cli("init")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.cwd / ".state" / "stock_market_watcher.db").is_file())
        self.assertTrue((self.cwd / "reports").is_dir())
        self.assertIn(str(self.cwd / ".state"), result.stdout)

    def test_summary_and_error_reports_use_working_directory(self):
        result = self.run_cli(
            "summarize", "--brand", "TREND", "--brand", "UNAVAILABLE",
            "--fixture", str(FIXTURE),
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(len(list((self.cwd / "reports").glob("TREND_*.md"))), 1)
        self.assertEqual(len(list((self.cwd / "reports").glob("UNAVAILABLE_*_error.md"))), 1)
        self.assertIn("reports", result.stdout)
        with closing(sqlite3.connect(self.cwd / ".state" / "stock_market_watcher.db")) as connection:
            self.assertGreater(connection.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0], 0)

    def test_watch_and_check_share_working_directory_state(self):
        watched = self.run_cli(
            "watch", "--brand", "AAPL", "--confirmed-ticker", "AAPL",
            "--fixture", str(FIXTURE),
        )
        self.assertEqual(watched.returncode, 0, watched.stderr)
        checked = self.run_cli(
            "watch-check", "--brand", "AAPL", "--brand", "UNAVAILABLE",
            "--fixture", str(FIXTURE),
        )
        self.assertEqual(checked.returncode, 1, checked.stderr)
        self.assertIn("Baseline established for AAPL", checked.stdout)
        self.assertEqual(len(list((self.cwd / "reports").glob("UNAVAILABLE_*_error.md"))), 1)
        self.assertIn("reports", checked.stderr)

    def test_invalid_state_directory_does_not_fall_back(self):
        (self.cwd / ".state").write_text("not a directory", encoding="utf-8")
        result = self.run_cli("init")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Error:", result.stderr)
        self.assertFalse((self.cwd / "stock_market_watcher.db").exists())

    def test_summary_rejects_future_end_date(self):
        result = self.run_cli(
            "summarize", "--brand", "TREND", "--fixture", str(FIXTURE),
            "--fromdate", "9999-12-31",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("end date cannot be in the future", result.stderr)


if __name__ == "__main__":
    unittest.main()