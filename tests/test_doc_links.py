"""Every relative link, image, srcset target and heading anchor in the repository's Markdown must resolve, and the
README shows the library's Python example as it is. A page that is not in the list is refused, and so is a notes file."""
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = [p for d in (".", "docs", "spec", "rattle/*", "tools/*", "examples", "examples/*", "examples/*/*", "tests", "tests/*") for p in sorted(ROOT.glob(f"{d}/*.md"))]
# Every Markdown file there is. A fact goes into one of them, not into a new one.
KNOWN_PAGES = {
    ".claude/skills/antt/SKILL.md", ".claude/skills/rattle/SKILL.md", ".claude/skills/rattle/references/errors.md",
    ".claude/skills/rattle/references/large.md", ".claude/skills/rattle/references/lemmas.md", "CLAUDE.md",
    "COMMERCIAL.md", "README.md", "docs/blend-astra.md", "docs/blends.md", "docs/clean-room.md",
    "docs/determinism-and-running-time.md", "docs/install.md", "docs/lean-gates.md", "docs/lean-to-antt.md",
    "docs/library.md", "docs/math.md", "docs/progress.md", "docs/reproduce.md",
    "docs/ruckig-comparison.md", "docs/speed.md", "docs/trust.md", "docs/verified-code.md",
    "examples/README.md", "examples/blender/README.md",
    "examples/blender/hand/README.md", "examples/blender/humanoid/README.md", "examples/delta/README.md",
    "examples/franka/README.md", "examples/gantry/README.md", "examples/humanoid/README.md",
    "examples/library/README.md", "examples/rail/README.md", "examples/two_joint_arm/README.md", "spec/motion.md",
    "tests/attacks/README.md",
}
MD_LINK = re.compile(r"""\]\(([^()\s]+)\)""")
ATTRIBUTE = re.compile(r'(?<![-\w])(src|srcset|href)="([^"]+)"')


def files():
    """Every file below the root, but for what the .gitignore files leave out. Needs no git and no repository."""
    for folder, folders, names in os.walk(ROOT):
        folders[:] = [f for f in folders
                      if f not in (".git", ".lake", ".dev-state", "__pycache__", "build") and not f.startswith("bazel-")]
        for name in names:
            yield (Path(folder) / name).relative_to(ROOT).as_posix()


def references(text):
    for link in MD_LINK.findall(text):
        yield link
    for attribute, value in ATTRIBUTE.findall(text):
        if attribute == "srcset":
            for candidate in value.split(","):
                url = candidate.strip().split()[0] if candidate.strip() else ""
                if url:
                    yield url
        else:
            yield value


def anchors(page):
    text = re.sub(r"^```.*?^```", "", page.read_text(), flags=re.M | re.S)
    slugs = (re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-")
             for h in re.findall(r"^#+ (.*)$", text, re.M))
    return set(slugs)


class DocLinks(unittest.TestCase):
    def test_relative_links_resolve(self):
        self.assertIn(ROOT / "README.md", PAGES)
        for page in PAGES:
            text = re.sub(r"^```.*?^```", "", page.read_text(), flags=re.M | re.S)
            for link in references(text):
                if re.match(r"\w+:", link):
                    continue
                with self.subTest(page=str(page.relative_to(ROOT)), link=link):
                    path, _, anchor = link.partition("#")
                    target = (page.parent / path).resolve() if path else page
                    self.assertTrue(target.exists(), "missing file")
                    if anchor and target.suffix == ".md":
                        self.assertIn(anchor, anchors(target))

    def test_no_new_pages_or_notes_files(self):
        found = list(files())
        pages = {f for f in found if f.lower().endswith(".md")}
        self.assertEqual(pages - KNOWN_PAGES, set(), "a new page: put the fact into a page there is")
        self.assertEqual(KNOWN_PAGES - pages, set(), "a page that is gone: take it off the list")
        notes = [f for f in found if re.search(r"(^|[/_.-])(notes?|todo|journal)([/_.-]|$)", f, re.I)]
        self.assertEqual(notes, [], "no notes files")

    def test_readme_shows_the_library_example_that_ci_runs(self):
        example = (ROOT / "examples" / "library" / "move.py").read_text()
        self.assertIn(f"```python\n{example}```", (ROOT / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
