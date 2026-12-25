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
OVER = ("motion", "controller", "joint_modes", "joint_loop", "ffi", "queries")
# The pattern package states things about velocity's `plan` and ramps' search, with their specs and models.
PATTERN = "determinism_and_steps"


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
        """The records that no longer match, and what the check prints."""
        with contextlib.redirect_stdout(io.StringIO()) as out:
            status = statements.main("check", self.root)
        names = {line.split("/")[1].split(".")[0] for line in out.getvalue().splitlines() if line.startswith("+++ ")}
        self.assertEqual(status, bool(names))
        return names, out.getvalue()

    def assert_refused(self, changed, *users):
        """The check fails, says that the text of `changed` changed, and lists `users` among those that depend on it."""
        names, report = self.failing()
        self.assertEqual(names, {changed})
        listed = re.search(rf"^Changed: {changed}\. Published crates that depend on it: (.*)\.$", report, re.M)
        self.assertLessEqual(set(users), set(listed.group(1).split(", ")))
        return report

    def assert_fails(self, file, old, new, changed, *users):
        self.edit(file, old, new)
        return self.assert_refused(changed, *users)

    def plant(self, file, text):
        """Adds `text` at the end of a file, which may be new."""
        path = self.root / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text((path.read_text() if path.exists() else "") + text)

    def update(self):
        self.assertEqual(statements.main("update", self.root), 0)

    def test_records_are_current(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(statements.main("check", ROOT), 0, out.getvalue())

    def test_every_binary_and_library_is_recorded(self):
        built = {p.parent.name for p in ROOT.glob("rattle/*/BUILD.bazel")
                 if "rattle_library(" in p.read_text() or "rattle_binary(" in p.read_text()}
        self.assertIn("ramps", built)
        self.assertEqual({p.stem for p in (ROOT / "statements").glob("*.txt")}, built | {"rattle"})

    def test_each_text_is_recorded_once_with_its_own_crate(self):
        titles = []
        for name, record in statements.statements(ROOT).items():
            found = re.findall(r"^== (rattle/\S+)$", record, re.M)
            self.assertEqual([title for title in found if title.split("/")[1] != name], [])
            titles += found
        self.assertEqual(len(titles), len(set(titles)))

    def test_the_same_source_files_are_recorded(self):
        self.assert_same_sources(ROOT)
        # The specs of fixed_duration import from its lemmas.
        record = statements.statements(ROOT)["fixed_duration"]
        self.assertIn("== rattle/fixed_duration/lemmas/Ramps.antt\n", record)

    def assert_same_sources(self, root):
        """Every source file of every crate, as when each record had the texts of its dependencies too. Only lemmas
        that no contract imports may be left out."""
        sources = {p.relative_to(root).as_posix()
                   for pattern in ("src/**/*.rt", "specs/**/*.antt", "lemmas/**/*.antt", "proofs/Impls.antt",
                                   "proofs/Impls/**/*.antt") for p in root.glob(f"rattle/*/{pattern}")}
        recorded = {title for record in statements.statements(root).values()
                    for title in re.findall(r"^== (rattle/\S+\.(?:rt|antt))$", record, re.M)}
        self.assertEqual(recorded - sources, set())
        left_out = sources - recorded
        self.assertEqual({file for file in left_out if file.split("/")[2] != "lemmas"}, set())
        contracts = "".join((root / file).read_text() for file in sources if file.split("/")[2] != "lemmas")
        for crate in {file.split("/")[1] for file in left_out}:
            build = (root / "rattle" / crate / "BUILD.bazel").read_text()
            for name in re.findall(r'\bname = "(\w+)"', build):  # Its library's, which need not be the folder's.
                self.assertNotIn(f"Rattle.{name}.specs.Lemmas", contracts)

    def test_weakened_bound(self):
        report = self.assert_fails(LIB, "1 // (2 ^ 51) * best", "1 // (2 ^ 41) * best", "velocity", PATTERN, *OVER)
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
        self.assert_fails(LIB, "horizon = nat 7000", "horizon = nat 700", "velocity", PATTERN, *OVER)

    def test_edited_shared_spec(self):
        self.assert_fails("rattle/ramps/specs/Lib.antt", "abbrev pub scaled", "abbrev pub scales",
                          "ramps", "any_joints", "durations", "position_state", "velocity_state", "position_jerk_state", "position_jerk_general",
                          "fixed_duration", "fixed_duration_general", "fixed_duration_state", "moving_axes", "moving_axes_general", "multi_axis", PATTERN,
                          "recovery", "unlimited", *OVER)

    def test_edited_model(self):
        self.assert_fails(MOTION, "(a, t) };", "(t, a) };", "velocity", PATTERN)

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
        self.assert_refused("position_jerk_state", "fixed_duration", "moving_axes")

    def test_changed_public_signature(self):
        self.assert_fails(MOTION, "pub fn plan(", "pub fn plan<const N: usize>(", "velocity", PATTERN, *OVER)

    def test_axiom_flag(self):
        self.assert_fails("rattle/fixed_duration/BUILD.bazel", "proofs = [],",
                          'proofs = [],\n    axioms = ["Prim.Axiom.lem"],', "fixed_duration", "moving_axes")

    def test_new_crate_without_a_record(self):
        self.plant("rattle/fresh/BUILD.bazel", 'rattle_library(name = "fresh", deps = ["//ramps"])\n')
        self.plant("rattle/fresh/src/lib.rt", "pub fn weak() {}\n")
        self.assert_refused("fresh")
        self.update()
        self.plant("rattle/over/BUILD.bazel", 'rattle_library(name = "over", deps = ["//fresh"])\n')
        self.plant("rattle/over/src/lib.rt", "pub fn weak() {}\n")
        self.update()
        self.assert_fails("rattle/fresh/src/lib.rt", "weak", "weaker", "fresh", "over")

    def test_dropped_dependency(self):
        """ramps' record can change with it: it lists what a crate above it takes from ramps."""
        self.edit("rattle/multi_axis/BUILD.bazel", '"//ramps",', "")
        names, report = self.failing()
        self.assertIn("multi_axis", names)
        self.assertIn("-position_jerk ramps\n+position_jerk\n", report)

    def test_other_rattle_commit(self):
        workflow = ".github/workflows/rattle.yml"
        self.edit(workflow, "RATTLE_COMMIT: ", "RATTLE_COMMIT: 0")
        self.assert_refused("rattle", "ramps", "velocity", "scurve", PATTERN, *OVER)

    def test_records_that_are_missing_empty_doubled_or_left_over(self):
        record = self.root / "statements/ramps.txt"
        text = record.read_text()
        conflict = f"<<<<<<< ours\n{text}=======\n{text}>>>>>>> theirs\n"
        for name, damaged in (("empty", ""), ("doubled", text + text), ("conflict", conflict)):
            with self.subTest(name):
                record.write_text(damaged)
                self.assert_refused("ramps")
        record.unlink()
        self.assert_refused("ramps")
        (self.root / "statements/gone.txt").write_text("== depends on\n\n")
        self.assertEqual(self.failing()[0], {"ramps", "gone"})
        self.update()
        self.assertEqual(self.failing()[0], set())
        self.assertEqual(record.read_text(), text)

    def test_a_lemma_that_a_spec_imports(self):
        """Of fixed_duration's specs, Search imports `hold` from the lemmas, and Lemmas.Scurve's `Ramp` is in Lib."""
        self.assert_fails("rattle/fixed_duration/lemmas/Ramps.antt", "\nhold ", "\nheld ", "fixed_duration",
                          "moving_axes")

    def plant_lemma(self, crate):
        self.plant(f"rattle/{crate}/lemmas/Extra.antt", "abbrev pub extra : ℕ\nextra = 1\n")

    def assert_lemma(self, recorded, crate="velocity"):
        """A change to the planted lemma of the crate is refused, or passes as proof does."""
        self.edit(f"rattle/{crate}/lemmas/Extra.antt", "extra = 1", "extra = 2")
        self.assertEqual(self.failing()[0], {crate} if recorded else set())
        self.edit(f"rattle/{crate}/lemmas/Extra.antt", "extra = 2", "extra = 1")

    def test_lemmas_that_no_contract_imports_are_left_out(self):
        self.plant_lemma("velocity")
        self.assertEqual(self.failing()[0], set())
        self.plant(LIB, "pub mod Lemmas\n")  # Which, with the next, lists the folder and imports nothing from it.
        self.plant("rattle/velocity/specs/Lemmas.antt", "-- The lemmas.\npub mod Extra\n")
        self.plant(LIB, "from Rattle.core.specs.Lemmas.Auto use auto\n")  # Rattle's lemmas, not the crate's.
        self.plant("rattle/velocity/proofs/Lib.antt", "from Rattle.velocity.specs.Lemmas.Extra use extra\n")
        self.update()
        self.assert_lemma(recorded=False)

    def test_every_way_to_import_a_lemma(self):
        self.plant_lemma("velocity")
        use = "from Rattle.velocity.specs.Lemmas.Extra use extra\n"
        ghost = "ghost { from Rattle.velocity.specs.Lemmas.Extra use extra };\n"
        for name, file, text in (
                ("its own spec", LIB, use),
                ("a spec of another crate", "rattle/velocity_state/specs/Lib.antt", use),
                ("a short name", LIB, "use Lemmas.Extra as E\n"),
                ("an alias", LIB, "use Rattle.velocity as V\nfrom V.specs.Lemmas.Extra use extra\n"),
                ("an alias that is another crate's name", LIB,
                 "use Rattle.velocity as ramps\nfrom ramps.specs.Lemmas.Extra use extra\n"),
                ("a definition in the folder's list, by a short name", "rattle/velocity/specs/Lemmas.antt",
                 "pub mod Extra\nfrom Extra use extra\nabbrev pub same : ℕ\nsame = extra\n"),
                ("a trait member", "rattle/velocity/proofs/Impls.antt", use),
                ("a ghost import of a source", MOTION, ghost),
                ("a clause", MOTION, "pub fn more() requires { specs.Lemmas.Extra.extra ≡ 1 } {}\n")):
            with self.subTest(name):
                path = self.root / file
                old = path.read_text() if path.exists() else None
                self.plant(file, text)
                self.update()
                self.assert_lemma(recorded=True)
                path.unlink() if old is None else path.write_text(old)
                self.update()
                self.assert_lemma(recorded=False)

    def test_a_lemma_of_a_library_that_is_not_named_as_its_folder(self):
        """ffi's library is motion_ffi, so its modules are Rattle.motion_ffi."""
        self.plant_lemma("ffi")
        self.plant("rattle/ffi/specs/Lib.antt", "from Rattle.motion_ffi.specs.Lemmas.Extra use extra\n")
        self.update()
        self.assert_lemma(recorded=True, crate="ffi")
        self.assert_same_sources(self.root)

    def test_a_lemma_that_an_imported_lemma_imports(self):
        self.plant_lemma("velocity")
        self.plant("rattle/ramps/lemmas/Over.antt", "from Rattle.velocity.specs.Lemmas.Extra use extra\n")
        self.update()
        self.assert_lemma(recorded=False)
        self.plant("rattle/velocity_state/specs/Lib.antt", "from Rattle.ramps.specs.Lemmas.Over use extra\n")
        self.update()
        self.assert_lemma(recorded=True)

    def test_what_main_names_in_a_program_without_a_library(self):
        """A constant or a type that only main.rt names, in no signature."""
        self.plant("rattle/app/BUILD.bazel", 'rattle_binary(name = "app")\n')
        self.plant("rattle/app/src/main.rt", "mod api;\nfn main() { api::run(api::LIMIT, api::Cap::new()); }\n")
        self.plant("rattle/app/src/api.rt", "pub const LIMIT: u64 = 10;\npub struct Cap { most: u64 }\n"
                                            "pub fn run(limit: u64, cap: u8) {}\n")
        self.update()
        for old, new in (("= 10;", "= 999;"), ("most: u64", "most: u8")):
            with self.subTest(old):
                self.edit("rattle/app/src/api.rt", old, new)
                self.assertEqual(self.failing()[0], {"app"})
                self.edit("rattle/app/src/api.rt", new, old)

    def test_a_crate_with_the_name_of_the_commit_record(self):
        self.plant("rattle/rattle/BUILD.bazel", 'rattle_library(name = "rattle")\n')
        self.plant("rattle/rattle/src/lib.rt", "pub fn weak() {}\n")
        with self.assertRaisesRegex(ValueError, "name of the pinned commit's record"):
            statements.statements(self.root)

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
            statements.statements(self.root)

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
        self.edit(MOTION, "let delta = vf - v0;", "/* { */ let delta = vf - v0; prove! {\n 1 // 2 ≡ 1 // 2\n };")
        self.edit(CHECK, "return Err(Error::InvalidInput);", "{ return Err(Error::InvalidInput); }")
        self.assertEqual(self.failing()[0], set())

    def test_double_slash_is_division_in_a_clause(self):
        found = statements.rust_tokens("fn f() ensures x { r ≡ n // 2 } {} // gone")
        self.assertEqual(found, ["fn", "f", "(", ")", "ensures", "x", "r ≡ n // 2", "{", "}"])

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
                    header = item[:statements.body(item, 0)]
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
        self.assertEqual(item[statements.body(item, 0):], ["{", "a", "}"])

    def test_clause_words_as_rust_names(self):
        for condition in ("if always", "while !spec", "match canceled", "if a && always", "if x.spec", "if a > always",
                          "if i < n && c > always", "if spec * panics_only_if", "let v = spec; if v == total_if"):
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

    def assert_items(self, code, *names):
        found = statements.items(statements.rust_tokens(code))
        self.assertEqual([statements.kind(item)[1] for item in found], list(names))

    def test_no_clause_is_looked_for_in_a_body(self):
        for first, last in (
                ("struct always {\n // {-\n }", "// -} }"),
                ("let _ = (always {\n // {-\n x: 0\n });", "let _ = ( // -} }\n );"),
                ("if a < { 1 } && c > always {\n // {-\n }", "// -} }"),
                ("let v = (spec { // {-\n });", "// -} }")):
            with self.subTest(first):
                code = f"fn helper() {{\n {first}\n}}\npub fn weak() {{}}\nfn close() {{\n {last}\n}}"
                self.assert_items(code, "helper", "weak", "close")

    def test_no_const_generic_is_looked_for_in_a_body(self):
        # Read as Rust, as for the end of the body, the first prove! goes on to the second.
        code = ("fn helper() {\n let _ = 0 < {\n prove! {\n -- { {\n 0 ≡ 0\n };\n 1\n };\n}\n"
                "pub fn weak() {}\nfn close() {\n prove! {\n -- } }\n 0 ≡ 0\n };\n}")
        with self.assertRaisesRegex(ValueError, "line .*prove! ends elsewhere"):
            statements.rust_tokens(code)
        self.assert_items(code.replace("-- { {", "").replace("-- } }", ""), "helper", "weak", "close")

    def test_a_prove_that_rust_reads_otherwise_is_refused(self):
        for block in ("{ 1 // 2 ≡ 1 // 2 }", "{\n -- }\n 0 ≡ 0\n }", "{\n x' ≡ '}'\n }"):
            with self.subTest(block), self.assertRaises(ValueError):
                statements.rust_tokens(f"fn f() {{ prove! {block}; }}\npub fn weak() {{}}")

    def test_every_literal(self):
        characters = (r"'x'", r"'é'", r"'{'", r"'}'", r"'\n'", r"'\''", r"'\\'", r"'\0'", r"'\x27'", r"'\x7B'",
                      r"'\u{27}'", r"'\u{1_F600}'", r"b'{'", r"b'\''", r"b'\xff'")
        strings = (r'"}\"{"', r'"\x27\u{7D}}"', '"}\\\n {"', r'b"}\xff"', r'c"}"', 'r"}\\"', 'r#"}"{"#',
                   'br##"}"#"##', r'cr"{"')
        for literal in characters + strings:
            with self.subTest(literal):
                # Twice, so that a quote left open by one would meet another.
                code = (f"fn helper() {{ let _ = ({literal}, '{{'); }}\npub fn weak() {{}}\n"
                        f"fn close() {{ {literal}; '}}'; }}")
                self.assert_items(code, "helper", "weak", "close")
                self.assertIn(literal, statements.rust_tokens(code))
        self.assert_items("fn f<'a>(x: &'a u8) -> &'a u8 { 'scan: loop { break 'scan x } }\npub fn weak() {}",
                          "f", "weak")

    def test_a_clause_after_a_name_of_a_type(self):
        for result, clauses in ((" -> spec", 0), (" -> &'a mut always", 0), (" -> *const canceled", 0),
                                (" -> a::spec", 0), (" -> spec spec", 1), (" -> &! spec", 1), (" -> u8 spec", 1),
                                (" where T: Copy + spec", 1), (" where l >= 1, logic l requires", 1),
                                (" -> impl Copy + requires", 1), (" -> *const ! ensures", 1)):
            with self.subTest(result):
                clause = " { x --}\n }" if clauses else ""
                item, = statements.items(statements.rust_tokens(f"pub fn f(){result}{clause} {{ }}"))
                self.assertEqual(sum(isinstance(token, statements.Block) for token in item), clauses)
                self.assertEqual(item[-2:], ["{", "}"])

    def test_ghost_items_and_fields(self):
        code = ("ghost { from a use b };\nghost D: { ℕ } = { 0 -- }\n };\n"
                "struct S { x: u8, ghost p: { x ≡ 0 -- }\n }, }\nenum E { A { ghost p: { ⊤ -- {\n } } }\n"
                "impl S { ghost q = { b'{' }; fn f(&self) {} }\nextern \"C\" { fn g(); }\npub fn weak() {}")
        found = statements.items(statements.rust_tokens(code))
        self.assertEqual([statements.kind(item)[0] for item in found],
                         ["ghost", "ghost", "struct", "enum", "impl", "other", "fn"])

    def test_what_cannot_be_read_for_certain_is_refused(self):
        for code in (
                # Quotes that nothing closes, escapes and characters that Rust has not, and brackets.
                'fn f() { "open }', "fn f() { 'ab' }", "fn f() { '\\q' }", 'fn f() { r#"open" }', "fn f() { ` }",
                "fn f() { \\ }", "fn f() { ≡ }", "fn f() {", "fn f() { ( } )", "fn f() }", "}",
                # Headers that are not of the grammar.
                "fn f() -> u8> {}", "type W = Few<u8>= u8;", "fn f(x: u8) -> Few<u8>= {}", "union U { a: u8 }",
                "fn f() ensures { ⊤ } x {}", "fn f() ensures {}", 'fn f() ensures { x "open\n" } {}',
                # AnTT where the tool does not read it.
                "struct S requires { ⊤ } {}", "ghost x { 0 };", "const C: u8 = ensures;",
                "fn f() { let g = |x| requires { ⊤ } { x }; }", "fn f() { fn g() ensures { ⊤ } {} }",
                'fn f() { let g = |x| for "C" { ⊤ } { x }; }', "fn f() { ghost y = { 0 }; }"):
            with self.subTest(code), self.assertRaises(ValueError):
                list(statements.items(statements.rust_tokens(code)))

if __name__ == "__main__":
    unittest.main()
