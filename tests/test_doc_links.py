"""Every relative link, image and heading anchor in the repository's Markdown must resolve."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = [p for d in (".", "docs", "spec", "rattle/*", "tools/*", "examples", "examples/*") for p in sorted(ROOT.glob(f"{d}/*.md"))]
LINK = re.compile(r"""\]\(([^()\s]+)\)|(?:src|srcset|href)="([^"]+)\"""")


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
            for link in (a or b for a, b in LINK.findall(text)):
                if re.match(r"\w+:", link):
                    continue
                with self.subTest(page=str(page.relative_to(ROOT)), link=link):
                    path, _, anchor = link.partition("#")
                    target = (page.parent / path).resolve() if path else page
                    self.assertTrue(target.exists(), "missing file")
                    if anchor and target.suffix == ".md":
                        self.assertIn(anchor, anchors(target))


if __name__ == "__main__":
    unittest.main()
