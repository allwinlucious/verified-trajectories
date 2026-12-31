"""Keep the Lean and AnTT quotations tied to their sources."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "docs/lean-to-antt.md"
CASES = {
    "With a jerk limit": ("PositionJerkGeneral1D", "closed_isLeast", ("Motion ", "NoLater ", "Answers ")),
    "Without a jerk limit": ("PositionState1D", "fastest_isLeast", ("Counted-by ", "Bow-Least ", "Bow-Told ")),
}


class LeanAnTTDoc(unittest.TestCase):
    def test_excerpts_have_exact_text_and_working_line_links(self):
        for page in (GUIDE,):
            with self.subTest(page=page.name):
                text = page.read_text()
                blocks = re.findall(r"^\[(\S+?):(\d+)-(\d+)\]\((\S+?)\)\n\n```\w*\n(.*?)^```$",
                                    text, re.M | re.S)
                self.assertTrue(blocks)
                self.assertEqual(text.count("```"), 2 * len(blocks))
                for path, start, end, link, code in blocks:
                    with self.subTest(source=path, start=start):
                        target, anchor = link.split("#")
                        self.assertEqual((page.parent / target).resolve(), ROOT / path)
                        self.assertEqual(anchor, f"L{start}-L{end}")
                        lines = (ROOT / path).read_text().splitlines(keepends=True)
                        self.assertTrue(1 <= int(start) <= int(end) <= len(lines))
                        self.assertEqual(code, "".join(lines[int(start)-1:int(end)]))

    def test_each_kind_links_to_its_theorem_and_clauses(self):
        guide = GUIDE.read_text()
        for heading, (module, theorem, clauses) in CASES.items():
            with self.subTest(heading=heading):
                part = guide.split(f"## {heading}\n")[1].split("\n## ")[0]
                self.assertIn(f"lean/Trajectories/{module}.lean:", part)
                self.assertIn(f"theorem {theorem} ", part)
                for clause in clauses:
                    self.assertIn(f"abbrev pub {clause}", part)
        self.assertIn("rattle/fast/src/one.rt:", guide)
        self.assertIn("ensures planned ", guide)


if __name__ == "__main__":
    unittest.main()
