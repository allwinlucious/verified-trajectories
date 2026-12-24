"""Every relative link, image, srcset target and heading anchor in the repository's Markdown must resolve, and the
README shows the library's Python example as it is."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = [p for d in (".", "docs", "spec", "rattle/*", "tools/*", "examples", "examples/*") for p in sorted(ROOT.glob(f"{d}/*.md"))]
MD_LINK = re.compile(r"""\]\(([^()\s]+)\)""")
ATTRIBUTE = re.compile(r'(?<![-\w])(src|srcset|href)="([^"]+)"')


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

    def test_readme_shows_the_library_example_that_ci_runs(self):
        example = (ROOT / "examples" / "library" / "move.py").read_text()
        self.assertIn(f"```python\n{example}```", (ROOT / "README.md").read_text())

    def test_readme_shows_the_theorem_and_the_contract_of_the_sources(self):
        readme = (ROOT / "README.md").read_text()
        for language, source in (("lean", "lean/Trajectories/PositionJerk1D.lean"),
                                 ("rust", "rattle/position_jerk/src/motion.rt")):
            blocks = re.findall(rf"^```{language}\n(.*?)^```", readme, re.M | re.S)
            self.assertEqual(len(blocks), 1, language)
            self.assertIn(blocks[0], (ROOT / source).read_text())


if __name__ == "__main__":
    unittest.main()
