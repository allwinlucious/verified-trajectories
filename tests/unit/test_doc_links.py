"""Every relative link, image, srcset target and heading anchor in the repository's Markdown must resolve, and the
README shows the library's Python example as it is. A page that is not in the list is refused, and so is a notes file."""
import os
import re
import unittest
from fnmatch import fnmatchcase
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGES = [p for d in (".", "docs", "packaging", "spec", "rattle/*", "tools/*", "examples", "examples/*", "examples/*/*", "tests", "tests/*") for p in sorted(ROOT.glob(f"{d}/*.md"))]
# Every Markdown file there is. A fact goes into one of them, not into a new one.
KNOWN_PAGES = {
    "packaging/RELEASE.md",
    ".claude/skills/antt/SKILL.md", ".claude/skills/rattle/SKILL.md", ".claude/skills/rattle/references/errors.md",
    ".claude/skills/rattle/references/large.md", ".claude/skills/rattle/references/lemmas.md", "CLAUDE.md",
    "COMMERCIAL.md", "README.md", "docs/blends.md", "docs/determinism-and-running-time.md", "docs/install.md",
    "docs/lean-to-antt.md", "docs/library.md", "docs/math.md", "docs/performance.md", "docs/progress.md",
    "docs/reproduce.md", "docs/trust.md",
    "examples/README.md", "examples/blender/README.md", "examples/blender/delta/README.md",
    "examples/blender/hand/README.md", "examples/blender/humanoid/README.md", "examples/delta/README.md",
    "examples/franka/README.md", "examples/gantry/README.md", "examples/humanoid/README.md",
    "examples/library/README.md", "examples/moveit/README.md", "examples/rail/README.md", "examples/two_joint_arm/README.md", "spec/motion.md",
    "tests/attacks/README.md",
}
MD_LINK = re.compile(r"""\]\(([^()\s]+)\)""")
ATTRIBUTE = re.compile(r'(?<![-\w])(src|srcset|href)="([^"]+)"')


def ignore_rules():
    """(folder, pattern) for every line of the .gitignore files and of Git's local exclude file."""
    git = ROOT / ".git"
    if git.is_file():  # a linked worktree: the exclude file is in the repository that it belongs to
        git = ROOT / git.read_text().split(":", 1)[1].strip()
        if (git / "commondir").is_file():
            git = git / (git / "commondir").read_text().strip()
    for folder, source in (("", ROOT / ".gitignore"), ("lean/", ROOT / "lean/.gitignore"), ("", git / "info/exclude")):
        for line in source.read_text().splitlines() if source.is_file() else []:
            if line.strip() and not line.startswith("#"):
                yield folder, line.strip()


def ignored(path, is_folder, rules):
    """Whether a rule leaves out this path. No rule here takes anything back with "!"."""
    for folder, pattern in rules:
        if not path.startswith(folder) or (pattern.endswith("/") and not is_folder):
            continue
        parts, wanted = path[len(folder):].split("/"), pattern.strip("/").split("/")
        if "/" not in pattern.rstrip("/"):  # a name, at any depth
            parts = parts[-1:]
        if len(parts) == len(wanted) and all(map(fnmatchcase, parts, wanted)):
            return True
    return False


def files():
    """Every file below the root but the ignored ones. Needs no git and no repository."""
    rules = list(ignore_rules())
    for folder, folders, names in os.walk(ROOT):
        here = Path(folder).relative_to(ROOT).as_posix()
        here = "" if here == "." else here + "/"
        folders[:] = [f for f in folders if f != ".git" and not ignored(here + f, True, rules)]
        yield from (here + name for name in names if not ignored(here + name, False, rules))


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
    def test_call_map(self):
        page = (ROOT / "docs/library.md").read_text()
        section = page.split("## How a call is answered\n", 1)[1].split("\n## ", 1)[0]
        names = re.findall(r"\[`(\w+)`\]\(\.\./rattle/ffi/src/(\w+\.rt)\) → "
                           r"\[`(\w+)`\]\(\.\./rattle/ffi/specs/(\w+\.antt)\)", section)
        headers = [name for p in (ROOT / "include").glob("*.h")
                   for name in re.findall(r"^uint32_t motion_(\w+)\(", p.read_text(), re.M)]
        self.assertCountEqual(headers, [name for name, *_ in names])
        ffi = ROOT / "rattle/ffi"
        for name, source, clause, spec in names:
            with self.subTest(call=name):
                code = (ffi / "src" / source).read_text()
                head = re.search(rf'pub extern "C" fn motion_{name}\b(.*?)\n\{{', code, re.S)
                self.assertIsNotNone(head)
                start = r"ensures\s*\{\s*"
                if clause in ("Samples", "Durations", "Recoveries"):
                    start += r"elim out \[\s*\| Some room ↦ elim \w+ \[\s*\| Some \w+ ↦ "
                self.assertRegex(head[1], start + rf"(?:specs\.)?{clause}\b")
                self.assertRegex((ffi / "specs" / spec).read_text(), rf"\bpub {clause} :")
                if source == "lib.rt":
                    self.assertEqual(spec, "Lib.antt")
                else:
                    self.assertRegex(code, rf"motion_ffi\.specs\.{Path(spec).stem} use\b[^}}]*\b{clause}\b")
        functions = re.findall(r"\[`(\w+)/(\w+)\.(\w+)`\]\(\.\./rattle/\1/src/\2\.rt\)", section)
        for crate, module, name in functions:
            path = ROOT / "rattle" / crate / "src" / (module + ".rt")
            self.assertTrue(re.search(rf"\bfn {name}\b", path.read_text()), f"{name} in {path}")
        documented = ["motion_"] + [n for name, _, clause, _ in names for n in (name, clause)]
        documented.extend(f"{crate}/{module}.{name}" for crate, module, name in functions)
        self.assertCountEqual(re.findall(r"`([^`]+)`", section), documented)

    def test_relative_links_resolve(self):
        self.assertIn(ROOT / "README.md", PAGES)
        blobs = "https://github.com/allwinlucious/verified-trajectories/blob/"
        release = blobs + "v" + (ROOT / "VERSION").read_text().strip() + "/"
        for page in PAGES:
            text = re.sub(r"^```.*?^```", "", page.read_text(), flags=re.M | re.S)
            for link in references(text):
                # Check the release links against this tree before the tag exists.
                if page == ROOT / "packaging/RELEASE.md" or (page == ROOT / "docs/install.md" and link.startswith(blobs)):
                    self.assertTrue(link.startswith(release), link)
                    link = "../" + link[len(release):]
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
