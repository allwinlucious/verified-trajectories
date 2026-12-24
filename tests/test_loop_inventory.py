"""tests/loops.py finds loops and recursions in toy sources, and reads and compares a toy table.

Nothing here reads the crates or the docs page: the table of the page describes one commit, and
`python tests/loops.py compare` prints how the sources have moved on, without failing.
"""
import io
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

import loops

TOY = '''#[total]
pub fn down(n: u64) -> u64
    requires {
        n < 9
    }
    ensures { result ≡ 0 }
{
    if n == 0 { return 0; }
    down(n - 1)
}

fn turns(n: u64) -> u64 {
    let mut i = 0;
    'outer: while i < n {
        i += 1;
    }
    for _ in 0..4 {
    }
    let last = loop { break 3; };
    let other = if n > 2 { while i > 0 { i -= 1; } 1 } else { 2 };
    i
}

fn plain(n: u64) -> u64 {
    // while this is a comment, loop { nothing }
    let looped = n; let meanwhile = n; let form = n;
    other::plain(n) + helper.plain(n)
}

fn generic<T>(n: u64) -> u64 {
    if n == 0 { 0 } else { generic::<T>(n - 1) }
}

impl Tree {
    fn depth(&self) -> u64 {
        self.depth() + Self::depth(self)
    }
}

fn copied(x: &[u64]) -> Vec<u64> {
    let mut out = Vec::with_capacity(x.len());
    out.extend_from_slice(x);
    out
}

fn ping(n: u64) -> u64 {
    if n == 0 { 0 } else { relay(n - 1) }
}

fn relay(n: u64) -> u64 {
    pong(n)
}

fn pong(n: u64) -> u64 {
    ping(n) + leaf(n)
}

fn leaf(n: u64) -> u64 {
    n
}
'''


class Scanner(unittest.TestCase):
    def scan(self, files):
        with tempfile.TemporaryDirectory() as folder:
            for name, text in files.items():
                path = Path(folder) / "rattle" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            return loops.found(Path(folder))

    def test_each_kind_is_found(self):
        self.assertEqual(self.scan({"toy/src/lib.rt": TOY}), Counter({
            ("toy", "src/lib.rt", "down", "recursion"): 1,
            ("toy", "src/lib.rt", "turns", "loop"): 4,
            ("toy", "src/lib.rt", "generic", "recursion"): 1,
            ("toy", "src/lib.rt", "depth", "recursion"): 1,
            ("toy", "src/lib.rt", "copied", "library"): 1,
            ("toy", "src/lib.rt", "ping", "recursion"): 1,
            ("toy", "src/lib.rt", "relay", "recursion"): 1,
            ("toy", "src/lib.rt", "pong", "recursion"): 1}))

    def test_a_submodule_is_named_by_its_path(self):
        rows = self.scan({"toy/src/a/b.rt": "fn f() {\n    loop {\n    }\n}\n"})
        self.assertEqual(rows, Counter({("toy", "src/a/b.rt", "f", "loop"): 1}))

    def test_main_and_the_pattern_package_are_left_out(self):
        text = "fn f() {\n    loop {\n    }\n}\n"
        self.assertEqual(self.scan({"toy/src/main.rt": text, "determinism_and_steps/src/lib.rt": text}), Counter())

    def test_no_sources_give_no_rows(self):
        self.assertEqual(self.scan({}), Counter())


HEAD = (loops.HEADING + "\n\n| Crate | File | Function | Kind | Count | Proved | Believed | One pass does |\n"
        "|---|---|---|---|---:|---|---|---|\n")


class Table(unittest.TestCase):
    ROW = "| a | `src/x.rt` | `f` | loop | 1 | m | b | w |\n"
    KEY = ("a", "src/x.rt", "f", "loop")

    def table(self, *rows):
        return HEAD + "".join(rows) + "\n## Next\n\n| b | `src/y.rt` | `g` | loop | 1 | m | b | w |\n"

    def test_a_row_is_read_and_the_next_section_is_not(self):
        self.assertEqual(loops.listed(self.table(self.ROW)), (Counter({self.KEY: 1}), []))

    def test_a_bar_inside_a_cell_does_not_end_the_cell(self):
        row = "| a | `src/x.rt` | `f` | loop | 2 | `\\|x\\|`: the length | `\\|x\\| + \\|y\\|` | one `add` of `\\|y\\|` steps |\n"
        self.assertEqual(loops.listed(self.table(row)), (Counter({self.KEY: 2}), []))
        self.assertEqual(loops.cells(row)[5:], ["`|x|`: the length", "`|x| + |y|`", "one `add` of `|y|` steps"])

    def test_an_empty_or_missing_table_is_a_problem(self):
        self.assertEqual(loops.listed(self.table())[1], ["the table of loops is empty"])
        self.assertEqual(loops.listed("nothing")[1], ["the page has no table of loops"])

    def test_a_duplicate_a_bad_and_a_boundless_row_are_problems(self):
        self.assertIn("duplicate row: a src/x.rt f loop", loops.listed(self.table(self.ROW, self.ROW))[1])
        self.assertEqual(loops.listed(self.table("| a | `src/x.rt` | `f` | jump | 1 | m | b | w |\n"))[1],
                         ["bad row: a src/x.rt f jump 1", "the table of loops is empty"])
        self.assertEqual(loops.listed(self.table("| a | `src/x.rt` | `f` | loop | 0 | m | b | w |\n"))[1][0],
                         "bad row: a src/x.rt f loop 0")
        self.assertEqual(loops.listed(self.table("| a | `src/x.rt` | `f` | loop | 1 |  | b | w |\n"))[1],
                         ["row without bounds: a src/x.rt f loop"])
        self.assertEqual(loops.listed(self.table("| a | `src/x.rt` | `f` | loop | 1 | m | b |\n"))[1],
                         ["row without bounds: a src/x.rt f loop"])

    def test_compare_says_what_is_new_what_is_gone_and_what_changed(self):
        other = ("a", "src/x.rt", "g", "recursion")
        self.assertEqual(loops.compare(Counter({self.KEY: 1}), self.table(self.ROW)), [])
        self.assertEqual(loops.compare(Counter({self.KEY: 1, other: 1}), self.table(self.ROW)),
                         ["new in the sources: a src/x.rt g recursion (1)"])
        self.assertEqual(loops.compare(Counter(), self.table(self.ROW)), ["only in the table: a src/x.rt f loop (1)"])
        self.assertEqual(loops.compare(Counter({self.KEY: 3}), self.table(self.ROW)),
                         ["a src/x.rt f loop: 3 in the sources, 1 in the table"])
        self.assertEqual(loops.compare(Counter({self.KEY: 1}), "nothing"),
                         ["the page has no table of loops", "new in the sources: a src/x.rt f loop (1)"])


class Command(unittest.TestCase):
    def test_compare_prints_and_does_not_fail(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(loops.main(["compare"]), 0)
        self.assertIn("differences from the table of docs/determinism-and-running-time.md", out.getvalue())

    def test_an_unknown_argument_is_refused(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(loops.main(["check"]), 2)


if __name__ == "__main__":
    unittest.main()
