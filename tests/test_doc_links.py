"""Every relative link, image, srcset target and heading anchor in the repository's Markdown must resolve, and the
README shows the library examples as they are."""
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

    def test_readme_shows_the_library_examples_that_ci_runs(self):
        readme = (ROOT / "README.md").read_text()
        for name in ("move.py", "move.cpp", "move.rs"):
            with self.subTest(file=name):
                self.assertIn((ROOT / "examples" / "library" / name).read_text() + "```", readme)


if __name__ == "__main__":
    unittest.main()
