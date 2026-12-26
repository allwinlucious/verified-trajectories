"""Keep the Lean and AnTT quotations tied to their sources."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/lean-to-antt.md"
CASES = {
    "velocity": ("Velocity1D", "fastest_isLeast"),
    "position": ("Position1D", "fastest_isLeast", "exists_moves_iff"),
    "position_jerk": ("PositionJerk1D", "fastest_isLeast"),
    "brake": ("Brake", "optimal_stop", "exists_stop"),
    "velocity_state": ("VelocityState1D", "fastest_isLeast"),
    "position_jerk_state": ("PositionJerkState1D", "fastest_isLeast"),
    "velocity_state for a position": ("PositionState1D", "fastest_isLeast"),
    "position_jerk_general": ("PositionJerkGeneral1D", "closed_isLeast"),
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

    def test_each_crate_links_to_its_theorems_and_contract(self):
        guide = GUIDE.read_text()
        for heading, (module, *names) in CASES.items():
            crate, *position = heading.split()
            with self.subTest(heading=heading):
                self.assertIn(f"## {heading}\n", guide)
                part = guide.split(f"## {heading}\n")[1].split("\n## ")[0]
                self.assertIn(f"lean/Trajectories/{module}.lean:", part)
                for name in names:
                    self.assertIn(f"theorem {name} ", part)
                if not position:  # it is read with the definitions that the section on the crate quotes
                    self.assertIn(f"rattle/{crate}/specs/Motion.antt:", part)
                    self.assertIn("abbrev pub IsLeast ", part)
                contract = "check.rt" if crate.endswith(("_state", "_general")) else "motion.rt"
                self.assertIn(f"rattle/{crate}/src/{contract}:", part)
                # position_jerk may also refuse, so optimality sits inside its one outcome contract.
                # position returns a profile or a refusal under `found`, optimality included.
                clause = {"position_jerk": "outcome", "position": "found", "velocity_state for a position": "fits"}.get(heading, "optimal")
                self.assertIn(f"ensures {clause} ", part)
