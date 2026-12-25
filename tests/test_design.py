"""Check installed entry points and bundled resources without an agent or network."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return path.read_text(encoding="utf-8")


class DesignTests(unittest.TestCase):
    def test_entry_points(self):
        skill = read(ROOT / "SKILL.md")
        readme = read(ROOT / "README.md")
        for name in ("design-init", "design-audit"):
            with self.subTest(command=name):
                entry = read(ROOT / "commands" / name / "SKILL.md")
                self.assertIn(f"\nname: {name}\n", entry)
                self.assertIn("(../../SKILL.md)", entry)
                self.assertIn(f"`{name}`", entry)
                self.assertIn(f"`{name}`", skill)
                for prefix in ("$project-guidance ", "/project-guidance ", "$", "/"):
                    self.assertIn(f"`{prefix}{name}`", readme)

    def test_local_links(self):
        for doc in ROOT.rglob("*.md"):
            for target in re.findall(r"\]\(([^)]+)\)", read(doc)):
                if target.startswith(("https://", "http://", "#")):
                    continue
                with self.subTest(doc=doc.name, target=target):
                    path = (doc.parent / target.split("#")[0]).resolve()
                    self.assertTrue(path.is_relative_to(ROOT) and path.is_file())

    def test_visual_check_is_portable(self):
        template = read(ROOT / "assets/frontend-design.md")
        self.assertTrue(template.startswith("---\nname: frontend-design\n"))
        self.assertIn("DESIGN.md", template)
        self.assertNotIn("../", template)
        for size in ("375×812", "768×1024", "1366×768", "1920×1080", "2560×1440"):
            self.assertIn(size, template)
            self.assertIn(size, read(ROOT / "README.md"))


if __name__ == "__main__":
    unittest.main()
