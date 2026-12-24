"""The table of loops in docs/determinism-and-running-time.md lists the loops and recursions of the sources, no more and no fewer."""
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import loops

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "determinism-and-running-time.md"
HEADING = "## Every loop and recursion"
WITHOUT = ("controller", "velocity", "velocity_state", "position_state")


def listed(text):
    """Counter of (crate, file, function, kind) from the table under the heading, and the problems of its rows."""
    if HEADING not in text:
        return Counter(), ["the page has no table of loops"]
    section = text.split(HEADING, 1)[1].split("\n## ", 1)[0]
    rows, problems = Counter(), []
    for line in section.split("\n"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else []
        # The table has `\|` inside cells for lengths: join what that split.
        if len(cells) < 5 or cells[0] in ("Crate", "") or set(cells[0]) <= set("-: "):
            continue
        crate, file, function, kind, count = cells[0], cells[1].strip("`"), cells[2].strip("`"), cells[3], cells[4]
        if kind not in ("loop", "recursion") or not count.isdigit() or int(count) < 1:
            problems.append(f"bad row: {line[:60]}")
            continue
        key = (crate, file, function, kind)
        if key in rows:
            problems.append(f"duplicate row: {' '.join(key)}")
        rows[key] += int(count)
        if any(not cell for cell in cells[5:8]) or len(cells) < 8:
            problems.append(f"row without bounds: {' '.join(key)}")
    if not rows:
        problems.append("the table of loops is empty")
    return rows, problems


def compare(in_sources, text):
    rows, problems = listed(text)
    for key in sorted(set(in_sources) | set(rows)):
        if in_sources[key] != rows[key]:
            problems.append(f"{' '.join(key)}: {in_sources[key]} in the sources, {rows[key]} in the table")
    return problems


class LoopInventory(unittest.TestCase):
    def test_the_table_lists_what_the_sources_have(self):
        self.assertEqual(compare(loops.found(), PAGE.read_text()), [])

    def test_the_totals_the_page_states(self):
        kinds = Counter()
        for (_, _, _, kind), n in loops.found().items():
            kinds[kind] += n
        self.assertIn(f"{kinds['loop']} loops and {kinds['recursion']} recursive functions", PAGE.read_text())

    def test_every_recursion_has_a_size_in_the_proofs_and_the_reverse(self):
        in_proofs = Counter()
        for path in (ROOT / "rattle").glob("*/proofs/Invariants.antt"):
            crate = path.relative_to(ROOT / "rattle").parts[0]
            if crate in loops.LEFT_OUT:
                continue
            for module, function in re.findall(r"^([a-z_]+)-(\w+)-size\b(?!-type)", path.read_text(), re.M):
                in_proofs[(crate, f"src/{module}.rt", function)] += 0
                in_proofs[(crate, f"src/{module}.rt", function)] = 1
        in_sources = Counter({key[:3]: n for key, n in loops.found().items() if key[3] == "recursion"})
        self.assertEqual(in_sources, in_proofs)

    def test_the_crates_said_to_have_none_have_none(self):
        crates = {key[0] for key in loops.found()}
        for crate in WITHOUT:
            self.assertTrue((ROOT / "rattle" / crate / "src").is_dir(), crate)
            self.assertNotIn(crate, crates)
        self.assertIn("`controller`, `velocity`, `velocity_state` and `position_state` have **no loop and no recursion**",
                      PAGE.read_text())

    def test_the_scanner_sees_each_kind(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "rattle" / "toy" / "src"
            source.mkdir(parents=True)
            (source / "lib.rt").write_text(
                "#[total]\npub fn down(n: u64) -> u64\n    requires {\n        n < 9\n    }\n    ensures { result ≡ 0 }\n{\n"
                "    if n == 0 { return 0; }\n    down(n - 1)\n}\n\n"
                "fn turns(n: u64) -> u64 {\n    let mut i = 0;\n    'outer: while i < n {\n        i += 1;\n    }\n"
                "    for _ in 0..4 {\n    }\n    loop {\n        break;\n    }\n    i\n}\n\n"
                "fn plain(n: u64) -> u64 {\n    other::plain(n) + self.plain(n)\n}\n")
            (source / "main.rt").write_text("fn main() {\n    loop {\n    }\n}\n")
            self.assertEqual(loops.found(Path(folder)), Counter({
                ("toy", "src/lib.rt", "down", "recursion"): 1, ("toy", "src/lib.rt", "turns", "loop"): 3}))

    def table(self, *rows):
        return HEADING + "\n\n| Crate | File | Function | Kind | Count | Proved | Believed | One pass does |\n" \
            "|---|---|---|---|---:|---|---|---|\n" + "".join(rows) + "\n## Next\n"

    def test_a_missing_an_extra_a_duplicate_and_an_empty_table_fail(self):
        row = "| a | `src/x.rt` | `f` | loop | 1 | m | b | w |\n"
        other = "| a | `src/x.rt` | `g` | recursion | 1 | m | b | w |\n"
        sources = Counter({("a", "src/x.rt", "f", "loop"): 1})
        self.assertEqual(compare(sources, self.table(row)), [])
        self.assertEqual(compare(sources, self.table(row, other)),
                         ["a src/x.rt g recursion: 0 in the sources, 1 in the table"])
        self.assertEqual(compare(sources + Counter({("a", "src/x.rt", "g", "recursion"): 1}), self.table(row)),
                         ["a src/x.rt g recursion: 1 in the sources, 0 in the table"])
        self.assertIn("duplicate row: a src/x.rt f loop", compare(sources, self.table(row, row)))
        self.assertIn("the table of loops is empty", compare(sources, self.table()))
        self.assertIn("the page has no table of loops", compare(sources, "nothing"))
        self.assertEqual(compare(sources + sources, self.table(row)),
                         ["a src/x.rt f loop: 2 in the sources, 1 in the table"])
        self.assertIn("row without bounds: a src/x.rt f loop",
                      compare(sources, self.table("| a | `src/x.rt` | `f` | loop | 1 |  | b | w |\n")))
        self.assertTrue(compare(sources, self.table("| a | `src/x.rt` | `f` | jump | 1 | m | b | w |\n")))


if __name__ == "__main__":
    unittest.main()
