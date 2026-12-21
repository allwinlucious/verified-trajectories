"""Keep the Lean and AnTT quotations tied to their sources."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/lean-to-antt.md"
README = ROOT / "README.md"
CASES = {
    "velocity": ("Velocity1D", "fastest_isLeast"),
    "position": ("Position1D", "fastest_isLeast", "exists_moves_iff"),
    "scurve": ("Jerk1D", "fastest_isLeast", "exists_changes_iff"),
    "position_jerk": ("PositionJerk1D", "fastest_isLeast"),
    "brake": ("Brake", "optimal_stop", "exists_stop"),
    "velocity_state": ("VelocityState1D", "fastest_isLeast"),
    "position_state": ("PositionState1D", "fastest_isLeast"),
    "position_jerk_general": ("PositionJerkGeneral1D", "closed_isLeast"),
}


class LeanAnTTDoc(unittest.TestCase):
    def test_excerpts_have_exact_text_and_working_line_links(self):
        for page in (README, GUIDE):
            with self.subTest(page=page.name):
                text = page.read_text()
                if page == README:
                    text = text.split("## From Lean to AnTT\n")[1].split("\n## ")[0]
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
        readme = README.read_text()
        self.assertIn("[From Lean to AnTT](#from-lean-to-antt)", readme)
        section = readme.split("## From Lean to AnTT\n")[1].split("\n## ")[0]
        guide = GUIDE.read_text()
        for crate, (module, *names) in CASES.items():
            with self.subTest(crate=crate):
                # The README table lists crates with a full optimality proof.
                index = section
                prefix = ""
                if crate == "position_jerk_general":
                    index = (ROOT / "spec/position-jerk-general-1dof.md").read_text()
                    prefix = "../"
                self.assertIn(f"[{crate}]({prefix}docs/lean-to-antt.md#{crate})", index)
                for name in names:
                    self.assertIn(f"{module}.{name}", index)
                self.assertIn(f"## {crate}\n", guide)
                part = guide.split(f"## {crate}\n")[1].split("\n## ")[0]
                self.assertIn(f"lean/Trajectories/{module}.lean:", part)
                for name in names:
                    self.assertIn(f"theorem {name} ", part)
                self.assertIn(f"rattle/{crate}/specs/Motion.antt:", part)
                self.assertIn("abbrev pub IsLeast ", part)
                contract = "check.rt" if crate in ("velocity_state", "position_state") else "motion.rt"
                self.assertIn(f"rattle/{crate}/src/{contract}:", part)
                self.assertIn("ensures optimal ", part)
        self.assertIn("theorem fastest_isLeast ", section)
        self.assertIn("abbrev pub IsLeast ", section)
