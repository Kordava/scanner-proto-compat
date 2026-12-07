"""Check scanner compatibility through the installed command."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipapp

ROOT = Path(__file__).resolve().parents[1]


class ScannerTest(unittest.TestCase):
    """Exercise exact snapshot updates and unsupported declarations."""

    def setUp(self):
        """Install the CLI and copy the released snapshot to a clean directory."""
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.app = self.directory / "scanner"
        zipapp.create_archive(ROOT / "src", self.app, interpreter=sys.executable)
        self.snapshot = self.directory / "scanner.lock"
        shutil.copyfile(ROOT / "examples/released.json", self.snapshot)

    def cli(self, operation, candidate):
        """Invoke a snapshot operation and return its process result."""
        return subprocess.run([self.app, operation, self.snapshot, candidate], cwd=self.directory,
                              capture_output=True, text=True, timeout=5)

    def test_explicit_update(self):
        """Require and honor an explicit update for a compatible addition."""
        candidate = ROOT / "examples/added.proto"
        self.assertEqual(self.cli("check", candidate).returncode, 1)
        self.assertEqual(self.cli("update", candidate).returncode, 0)
        self.assertEqual(self.cli("check", candidate).stdout.strip(), "snapshot current")

    def test_bad_candidates_keep_snapshot(self):
        """Keep the original bytes after a reassigned field or invalid schema."""
        original = self.snapshot.read_bytes()
        result = self.cli("update", ROOT / "examples/reassigned.proto")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Scan tag 1", result.stderr)
        unsupported = self.directory / "unknown.proto"
        unsupported.write_text('syntax = "proto3"; import "other.proto";')
        self.assertEqual(self.cli("update", unsupported).returncode, 2)
        self.assertEqual(self.snapshot.read_bytes(), original)
