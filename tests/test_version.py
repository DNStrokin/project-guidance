import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_version import inspect, releases  # noqa: E402


class MigrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "references").mkdir()
        self.history = self.root / "references/migrations.md"
        self.history.write_text("## 1.0.0\nA\n## 1.2.0\nB\n## 1.10.0\nC\n")
        (self.root / "VERSION").write_text("1.10.0\n")
        self.doc = self.root / "AGENTS.md"
        self.doc.write_bytes(b"\xef\xbb\xbf# Project\r\n")

    def mark(self, version):
        with self.doc.open("ab") as out:
            out.write(f"<!-- project-guidance: {version} -->\r\n".encode())

    def check(self, *others):
        return inspect([self.doc, *others], self.root)

    def test_real_history_and_read_only_cli(self):
        target = releases(ROOT)[-1]
        self.mark(target)
        original = self.doc.read_bytes()
        command = [sys.executable, "-B", str(ROOT / "scripts/check_version.py"), str(self.doc)]
        for _ in range(2):
            result = json.loads(subprocess.check_output(command))
            self.assertEqual(result["status"], "current")
            self.assertEqual(result["pending"], [])
            self.assertEqual(self.doc.read_bytes(), original)
        self.mark(target)
        proc = subprocess.run(command, capture_output=True)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["status"], "error")

    def test_upgrade_from_first_version_uses_real_history(self):
        self.mark("1.0.0")
        before = self.doc.read_bytes()
        result = inspect([self.doc], ROOT)
        self.assertEqual(result["status"], "upgrade")
        self.assertEqual(result["pending"][0], "1.1.0")
        self.assertEqual(result["pending"][-1], result["target"])
        self.assertEqual(self.doc.read_bytes(), before)

    def test_design_rules_survive_version_check(self):
        self.doc.write_text("Read DESIGN.md and frontend-design.\n", encoding="utf-8")
        self.mark("1.1.0")
        before = self.doc.read_bytes()
        result = inspect([self.doc], ROOT)
        self.assertEqual(result["status"], "upgrade")
        self.assertEqual(result["pending"][0], "1.2.0")
        self.assertEqual(self.doc.read_bytes(), before)
        self.assertEqual(list(self.root.glob("*.md")), [self.doc])

    def test_unversioned(self):
        self.assertEqual(self.check()["status"], "unversioned")
        self.assertEqual(self.check()["pending"], ["1.0.0", "1.2.0", "1.10.0"])

    def test_sequential_upgrade(self):
        self.mark("1.0.0")
        result = self.check(self.doc)
        self.assertEqual(result["status"], "upgrade")
        self.assertEqual(result["pending"], ["1.2.0", "1.10.0"])

    def test_newer_and_unknown(self):
        for v, status in [("1.11.0", "newer"), ("2.0.0", "newer"), ("1.1.0", "unknown")]:
            self.doc.write_bytes(b"")
            self.mark(v)
            self.assertEqual(self.check()["status"], status)

    def test_duplicate_markers(self):
        self.mark("1.0.0")
        second = self.root / "CLAUDE.md"
        second.write_bytes(self.doc.read_bytes())
        with self.assertRaises(ValueError):
            self.check(second)

    def test_bad_or_misplaced_marker(self):
        for version in ["1.2", "1.2.03", "v1.0.0", "1.0.0-beta", ""]:
            self.doc.write_bytes(b"")
            self.mark(version)
            with self.assertRaises(ValueError):
                self.check()
        self.doc.write_text("<!-- project-guidance: 1.0.0 -->\n# Title")
        with self.assertRaises(ValueError):
            self.check()

    def test_missing_file_stops_inspection(self):
        with self.assertRaises(FileNotFoundError):
            self.check(self.root / "missing.md")
        with self.assertRaises(ValueError):
            self.check(self.root)

    def test_multiple_files_and_one_common_marker(self):
        other = self.root / "CLAUDE.md"
        other.write_text("@AGENTS.md")
        self.mark("1.2.0")
        result = inspect([other, self.doc], self.root)
        self.assertEqual(result["source"], str(self.doc.resolve()))
        self.assertEqual(result["marker"], "<!-- project-guidance: 1.10.0 -->")
        self.assertEqual(result["pending"], ["1.10.0"])

    def test_inconsistent_history(self):
        for text in ["", "## 1.0.0\nA", "## 1.0.0\nA\n## 1.10.0",
                     "## 1.0.0\nA\n## 1.0.0\nB\n## 1.10.0\nC",
                     "## 1.0.0\nA\n## 2.0.0\nB\n## 1.10.0\nC"]:
            self.history.write_text(text)
            with self.assertRaises(ValueError):
                self.check()


if __name__ == "__main__":
    unittest.main()
