"""The lock on the proved promises (tools/statements.py) fails on a weaker promise, and only on a change of tokens."""
import contextlib
import io
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import statements  # noqa: E402

MOTION = "rattle/velocity/src/motion.rt"
LIB = "rattle/velocity/specs/Lib.antt"
CHECK = "rattle/velocity_state/src/check.rt"


# The libraries over the solvers: their promises are stated with the solvers' specs, so these lock them too.
OVER = ("motion", "ffi")


class Lock(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for folder in ("rattle", "statements", ".github"):
            shutil.copytree(ROOT / folder, self.root / folder, ignore=shutil.ignore_patterns("bazel-*"))

    def edit(self, file, old, new):
        path = self.root / file
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1))

    def failing(self):
        """The crates whose statement no longer matches, and what the check prints."""
        with contextlib.redirect_stdout(io.StringIO()) as out:
            status = statements.main("check", self.root)
        names = {line.split("/")[1].split(".")[0] for line in out.getvalue().splitlines() if line.startswith("+++ ")}
        self.assertEqual(status, bool(names))
        return names, out.getvalue()

    def assert_fails(self, file, old, new, *crates):
        self.edit(file, old, new)
        self.assertEqual(self.failing()[0], set(crates))

    def test_records_are_current(self):
        self.assertEqual(statements.differences(ROOT), [])

    def test_every_binary_and_library_is_recorded(self):
        built = {p.parent.name for p in ROOT.glob("rattle/*/BUILD.bazel")
                 if "rattle_library(" in p.read_text() or "rattle_binary(" in p.read_text()}
        self.assertIn("ramps", built)
        self.assertEqual({p.stem for p in (ROOT / "statements").glob("*.txt")}, built)

    def test_weakened_bound(self):
        self.edit(LIB, "1 // (2 ^ 51) * best", "1 // (2 ^ 41) * best")
        names, report = self.failing()
        self.assertEqual(names, {"velocity", *OVER})
        self.assertIn("-  abs (val t - best) ≤ 1 // (2 ^ 51) * best", report)
        self.assertIn("+  abs (val t - best) ≤ 1 // (2 ^ 41) * best", report)

    def test_added_precondition(self):
        self.assert_fails(CHECK, "    ensures optimal {", "    requires { specs.Finite v0 }\n    ensures optimal {",
                          "velocity_state")

    def test_added_precondition_on_a_public_function(self):
        self.assert_fails(MOTION, "requires { specs.Duration t_f }",
                          "requires { specs.Duration t_f }\n    requires { specs.Velocity t_f }", "velocity")

    def test_dropped_claim(self):
        self.assert_fails(MOTION, "    ensures optimal { specs.OptimalResult v0 vf a_max a_min result }\n", "",
                          "velocity")

    def test_dropped_library_claim(self):
        self.assert_fails("rattle/motion/src/plan.rt", "    ensures planned { specs.Planned input.now result }\n", "",
                          "motion")

    def test_edited_spec_definition(self):
        self.assert_fails(LIB, "horizon = nat 7000", "horizon = nat 700", "velocity", *OVER)

    def test_edited_shared_spec(self):
        self.assert_fails("rattle/ramps/specs/Lib.antt", "abbrev pub number", "abbrev pub numbers",
                          "ramps", "position_state", "velocity_state", *OVER)

    def test_edited_model(self):
        self.assert_fails(MOTION, "(a, t) };", "(t, a) };", "velocity")

    def test_other_function_called(self):
        self.assert_fails("rattle/velocity/src/main.rt", "match run_case(", "match motion::plan(", "velocity")

    def test_unproved_module(self):
        self.assert_fails("rattle/velocity/BUILD.bazel", 'name = "velocity",',
                          'name = "velocity",\n    unproved = ["motion"],', "velocity")

    def test_unproved_module_of_a_shared_library(self):
        self.assert_fails("rattle/ramps/BUILD.bazel", 'name = "ramps",', 'name = "ramps",\n    unproved = ["motion"],',
                          "ramps")

    def test_dropped_claim_of_a_shared_library(self):
        self.assert_fails("rattle/ramps/src/input.rt", "ensures back { result ≡ false → ¬ (specs.Finite x) }", "",
                          "ramps")

    def test_weakened_function_that_the_program_does_not_call(self):
        path = self.root / "rattle/position_jerk_state/src/motion.rt"
        head, tail = path.read_text().split("pub fn solve<", 1)
        tail, count = re.subn(r"ensures \{.*?\n    \}\n", "ensures { ⊤ }\n", tail, count=1, flags=re.S)
        self.assertEqual(count, 1)
        path.write_text(head + "pub fn solve<" + tail)
        self.assertEqual(self.failing()[0], {"position_jerk_state"})

    def test_added_items(self):
        """A public function, method or macro that no program calls is part of what a library offers."""
        for item in ("impl Joint { pub fn weak(&self) -> f64 { self.distance } }",
                     "impl Clone for Cap { fn clone(&self) -> Cap { loop {} } }",
                     "pub const fn weak(x: u64) -> u64 { x }", "pub const unsafe fn weak(x: u64) -> u64 { x }",
                     "#[unsafe(no_mangle)] extern \"C\" fn weak(x: u64) -> u64 { x }",
                     "pub struct Weak { pub x: u64 }", "macro_rules! weak { () => { pub fn weak() {} } }",
                     "pub fn weak() -> Few<{ 3 }> ensures { ⊤ } { few() }"):
            with self.subTest(item):
                path = self.root / "rattle/multi_axis/src/solve.rt"
                text = path.read_text()
                path.write_text(f"{text}\n{item}\n")
                self.assertEqual(self.failing()[0], {"multi_axis"})
                path.write_text(text)

    def test_method_bodies_are_ignored_and_their_contracts_are_not(self):
        path = self.root / "rattle/multi_axis/src/solve.rt"
        text, method = path.read_text(), "\nimpl Joint { pub fn d(&self) -> f64 ensures { ⊤ } { self.distance } }\n"
        path.write_text(text + method)
        self.assertEqual(statements.main("update", self.root), 0)
        path.write_text(text + method.replace("{ self.distance }", "{ let d = self.distance; d }"))
        self.assertEqual(self.failing()[0], set())
        path.write_text(text + method.replace("ensures { ⊤ } ", ""))
        self.assertEqual(self.failing()[0], {"multi_axis"})

    def test_select_and_extra_c_sources(self):
        self.edit("rattle/velocity/BUILD.bazel", 'name = "velocity",',
                  'name = "velocity",\n    proved = select({"//conditions:default": False}),')
        self.edit("rattle/ffi/BUILD.bazel", "linkshared = True,", 'linkshared = True,\n    srcs = ["extra.c"],')
        self.assertEqual(self.failing()[0], {"velocity", "ffi"})

    def test_a_hash_in_a_string_hides_nothing(self):
        build = "rattle/velocity/BUILD.bazel"
        self.edit(build, 'name = "velocity",', 'name = "velocity", tags = ["#"],')
        self.assertEqual(statements.main("update", self.root), 0)
        self.assert_fails(build, 'tags = ["#"],', 'tags = ["#"], unproved = ["motion"],', "velocity")

    def test_dependencies_in_any_form(self):
        path = self.root / "rattle/position_state/BUILD.bazel"
        text = path.read_text()
        for form in ("'//ramps'", '"//ramps:ramps"', '"@//ramps"', '"""//ramps"""',
                     '] + select({"//conditions:default": ["//ramps"]}) + ['):
            with self.subTest(form):
                path.write_text(text.replace('"//ramps"', form))
                self.assertEqual(statements.with_dependencies(self.root, "position_state"), ["position_state", "ramps"])
        path.write_text(text.replace('"//ramps"', '# "//ramps"'))
        self.assertEqual(statements.with_dependencies(self.root, "position_state"), ["position_state"])

    def test_other_sources_are_refused(self):
        (self.root / "rattle/velocity/src/more.rs").write_text("pub fn weak() {}")
        with self.assertRaisesRegex(ValueError, "only .rt sources"):
            statements.statement(self.root, "velocity")

    def test_update_accepts_a_change(self):
        self.edit(LIB, "horizon = nat 7000", "horizon = nat 700")
        self.assertEqual(statements.main("update", self.root), 0)
        self.assertEqual(self.failing()[0], set())

    def test_comments_layout_and_bodies_are_ignored(self):
        self.edit(LIB, "-- Canonical", "{- a {- nested -} comment -}\n-- Another\n-- Canonical")
        self.edit(LIB, "Between lo hi x = T (le lo x) × T (le x hi)",
                  "Between lo hi x =\n      T (le lo x)   -- lower\n      × T (le  x hi)")
        self.edit(MOTION, "requires { specs.Duration t_f }",
                  "// Rust comment {\n    requires {\n        specs.Duration t_f -- AnTT comment }\n    }")
        self.edit(MOTION, "let delta = vf - v0;", "/* { */ let delta = vf - v0; prove! { 1 // 2 ≡ 1 // 2 };")
        self.edit(CHECK, "return Err(Error::InvalidInput);", "{ return Err(Error::InvalidInput); }")
        self.assertEqual(self.failing()[0], set())

    def test_double_slash_is_division_in_a_clause(self):
        clause = statements.rust_tokens("ensures x { r ≡ n // 2 } // gone")
        self.assertEqual(clause, ["ensures", "x", "r ≡ n // 2"])

    FORMS = [f"{word}{star}{name} {{ {said} }}" for word in statements.CLAUSES for star in ("", "*")
             for name in ("", " bad", " spec") for said in ("x ≡ {0}", "⊤", "ok", "spec", "*")]
    FORMS += ["ghost n: { ℕ }", 'for "C" { x ≡ 0 }']

    def test_every_form_of_clause(self):
        for form in self.FORMS:
            # Before another clause, and directly before the body.
            for clauses in (f"{form} ensures good {{ result ≡ x }}", f"ensures good {{ result ≡ x }} {form}"):
                with self.subTest(clauses):
                    code = f"pub fn f(x: u64) -> u64 {clauses} {{ x }}"
                    item, = statements.items(statements.rust_tokens(code))
                    header = statements.header(item)
                    self.assertEqual(sum(isinstance(token, statements.Block) for token in header), 2)
                    self.assertEqual(item[len(header):], ["{", "x", "}"])

    def test_a_private_function_hides_nothing_after_it(self):
        for form in self.FORMS:
            for public in ("pub fn weak() {}", "impl Joint { pub fn weak(&self) {} }"):
                with self.subTest(form=form, public=public):
                    found = statements.items(statements.rust_tokens(f"fn helper() {form} {{ }}\n{public}"))
                    self.assertEqual([statements.kind(item)[0] for item in found],
                                     ["fn", "impl" if public.startswith("impl") else "fn"])

    def test_a_swallowing_private_function_fails_the_lock(self):
        for file, public, crate in (("rattle/multi_axis/src/solve.rt", "pub fn weak() {}", "multi_axis"),
                                    ("rattle/ffi/src/lib.rt", '#[unsafe(no_mangle)] pub extern "C" fn weak() {}', "ffi")):
            for form in ("ensures* { ⊤ }", "ensures { ok }"):
                with self.subTest(file=file, form=form):
                    path = self.root / file
                    text = path.read_text()
                    path.write_text(f"{text}\nfn helper() {form} {{ }}\n{public}\n")
                    self.assertEqual(self.failing()[0], {crate})
                    path.write_text(text)

    def test_const_generics(self):
        for code, shown in (
                ("pub fn weak() -> Few<{ 3 }> ensures { ⊤ } { few() }", "pub fn weak() -> Few<{ 3 }>\n  ensures { ⊤ }"),
                ("pub fn weak(x: Two<u8, { N + 1 }>) requires { P } {}",
                 "pub fn weak(x: Two<u8, { N + 1 }>)\n  requires { P }"),
                ("impl Few<{ 3 }> { pub fn f(&self) {} }", "impl Few<{ 3 }> {\n  pub fn f(&self)\n}"),
                ("impl Few<[u8; { 3 }]> { pub fn f(&self) {} }", "impl Few<[u8; { 3 }]> {\n  pub fn f(&self)\n}"),
                ("pub struct W<const N: usize = { 3 }> { x: u8 }", None),
                ("pub type W = Few<{ 3 }>;", "pub type W =\n  Few<{ 3 }>;")):
            with self.subTest(code):
                item, = statements.items(statements.rust_tokens(code))
                if shown:
                    self.assertEqual(statements.promise(item), shown)

    def test_a_trailing_comma_of_where_opens_the_body(self):
        item, = statements.items(statements.rust_tokens("pub fn f<T: Few<u8>>(a: T) where T: Copy, { a }"))
        self.assertEqual(item[len(statements.header(item)):], ["{", "a", "}"])

    def test_clause_words_as_rust_names(self):
        for condition in ("if always", "while !spec", "match canceled", "if a && ensures", "if x.spec", "if a > always",
                          "if i < n && c > always", "if spec * requires", "let v = spec; if v == total_if"):
            for inside in ("// }\n 0", "'{'; 0", "a --b\n"):
                with self.subTest(condition=condition, inside=inside):
                    code = f"fn f() {{ {condition} {{ {inside} }} }}\npub fn weak() {{}}"
                    found = statements.items(statements.rust_tokens(code))
                    self.assertEqual([statements.kind(item)[1] for item in found], ["f", "weak"])

    def test_clauses_after_every_end_of_a_signature(self):
        for result in ("", " -> !", " -> ()", " -> [u8; 3]", " -> Vec<u8>", " -> Vec<Vec<u8>>", " -> Vec<&&u8>",
                       " -> Few<{ 3 }>", " -> *const u8", " where T: Copy,"):
            with self.subTest(result):
                item, = statements.items(statements.rust_tokens(f"pub fn f<T>(){result} ensures {{ x --}}\n }} {{ }}"))
                self.assertEqual([token for token in item if isinstance(token, statements.Block)], ["x"])

    def test_const_functions_and_raw_strings_end_where_they_should(self):
        code = 'const fn f() {} static mut A: u8 = { 1 }; fn g() { r#"}"#; r"\\" } const B: u8 = { 2 };'
        found = [statements.kind(item)[:2] for item in statements.items(statements.rust_tokens(code))]
        self.assertEqual(found, [("fn", "f"), ("static", "A"), ("fn", "g"), ("const", "B")])


if __name__ == "__main__":
    unittest.main()
