# What CI checks about the Lean proofs

[`.github/workflows/lean.yml`](../.github/workflows/lean.yml) builds [`lean/`](../lean/) and runs four gates. Each has
a test that plants faults and expects the gate to fail.

| Gate | It fails when | Faults its test plants |
|---|---|---|
| Statement lock, [`Statements.lean`](../lean/scripts/Statements.lean) | what a public theorem says, or a definition it rests on, differs from [`lean/statements.txt`](../lean/statements.txt) | [`test_statements.sh`](../lean/scripts/test_statements.sh): a stronger hypothesis; a changed definition under an unchanged theorem; a claim added or removed; a build that is out of date; a source that nothing imports; a second library in the project |
| Package check, [`check_packages.sh`](../lean/scripts/check_packages.sh) | a package is not at its recorded commit, has a changed or added file, or its compiled files differ from [`lean/packages.sha256`](../lean/packages.sha256) | [`test_packages.sh`](../lean/scripts/test_packages.sh): a compiled file with other bytes; a new compiled file; a changed source |
| Axiom check, [`CheckAxioms.lean`](../lean/scripts/CheckAxioms.lean) | a declaration uses `sorry` or an axiom beyond `propext`, `Classical.choice`, `Quot.sound` | [`test_check_axioms.sh`](../lean/scripts/test_check_axioms.sh): a `sorry`, an axiom, a source that nothing imports |
| Kernel replay, [`replay.sh`](../lean/scripts/replay.sh) | Lean's kernel refuses a declaration of a compiled `Trajectories` module | [`test_replay.sh`](../lean/scripts/test_replay.sh): a "proof" of `False` written into a compiled file past the kernel, in this library and in a second one; a source that was not compiled; a build that is out of date |

To run them, in `lean/`:

```
docker compose run --rm lean lake exe cache get
docker compose run --rm lean scripts/check_packages.sh
docker compose run --rm lean lake build
docker compose run --rm lean lake env lean scripts/Statements.lean
docker compose run --rm lean lake env lean scripts/CheckAxioms.lean
docker compose run --rm lean scripts/replay.sh
```

## The statement lock

`lean/statements.txt` holds, read from the compiled environment and not from the source text:

- every public theorem of the `Trajectories` modules, and every public definition whose type is a proposition;
- every `Trajectories` definition, structure and inductive type that these statements rest on, directly or through
  one another, with bodies and fields; and the statements of the lemmas that those bodies use;
- for each, a SHA-256 of the exact term, and the term as Lean prints it. The printed text leaves out proofs inside
  terms and most implicit and instance arguments; the hash covers them;
- the toolchain, the commits and addresses of the packages, and `lakefile.toml`.

A change of any of these fails CI until the file is rewritten, so it appears in the pull request's diff. To rewrite it,
in `lean/` after `lake build`:

```
docker compose run --rm -e LEAN_STATEMENTS=update lean lake env lean scripts/Statements.lean
```

The script also fails if a module is imported that is not `Trajectories`, the toolchain's or a listed package's, so
that nothing outside the reach of the other gates can stand under a statement.

**It guarantees** that no statement changes without the record changing with it.

**It does not guarantee:**

- that a statement is the right one, matches `spec/`, or has hypotheses that can be met. Somebody has to read the diff;
  the gate only makes sure there is one. Nothing stops a weaker statement from being recorded.
- anything against an author who sets out to fool it. It is Lean code in this repository that runs on modules of this
  repository, and a change may edit the script, the record or the workflow too; review those alike.
- a record of what no public claim rests on: proofs, unused definitions and unused private lemmas.
- the text of definitions from Lean, Mathlib and other packages. Their commits and compiled bytes are pinned, so a
  change shows as a changed pin, not as a changed definition.
- anything about the Rattle contracts, which [`tools/statements.py`](../tools/statements.py) locks, or the
  agreement between the two.

It can also fail when nothing changed in meaning, for example when Lean names or elaborates a helper in another way.
Read the diff and record it.

## The package check

`lake exe cache get` downloads Mathlib's compiled files, several gigabytes, and nothing checks their hashes on the
way. `lake build` then runs code from them: tactics, elaborators, initializers. So `check_packages.sh` runs in between.
It reads the files and loads none of them:

- each package of `lake-manifest.json` is at its commit, and `git status` finds no file changed or added;
- one SHA-256 over the compiled files (`.olean`, `.ir` and any other file under `.lake/build/lib` that is not one of
  Lake's `.trace` and `.hash` notes, an editor's `.ilean`, or a file under `mathlib/.lake/build/lib/lean/Cache/`) is
  the one in `lean/packages.sha256`.

After a change of a package or of the toolchain, run `scripts/check_packages.sh update` on a fresh
`lake exe cache get`.

**It guarantees** that CI builds on the same package files as those the record was made from.

**It does not guarantee** that those files were built from the pinned sources, or are harmless: they are trusted as
they were when recorded. It does not hash anything under `mathlib/.lake/build/lib/lean/Cache/`, the compiled files
of Mathlib's `Cache` tool that `lake exe cache` builds for itself; no module here imports `Cache`. It also does not
look at JavaScript for the editor, and it cannot help if `lake exe cache get` or the unpacking program is at fault:
both come from the pinned sources and toolchain.

## The kernel replay

`replay.sh` runs `leanchecker`, which every Lean toolchain from 4.28 on contains (it was `lean4checker` before), so
it has the repository's Lean version. It reads the compiled files and gives each declaration of the `Trajectories`
modules to the kernel again, without the elaborator or any tactic. It runs one process for each module, as one process
for all of them needs about 9 GB. It fails if the project has compiled a module under another name, which would not be
replayed, or if the root `Trajectories.lean` holds anything but imports, as `leanchecker` cannot be asked for it alone.

**It guarantees** that the compiled declarations of those modules type-check in the kernel, also ones that a
metaprogram, the option `debug.skipKernelTC` or a changed file put there without a check.

**It does not guarantee:**

- anything against a bug in the kernel. It is the same kernel as in the build, run again, not a second
  implementation; its own documentation calls it "not an external verifier".
- that what the modules import is sound. The packages are taken as their compiled files say. `replay.sh --fresh`
  replays those too; CI does so only on a manual run with `fresh_replay` ticked.
- anything about `unsafe` and `partial` definitions, which it skips. No theorem can use them.
- anything about axioms, which it accepts (the axiom check refuses them), or about which statements are proved (the
  statement lock does that).

## Downloads

The Lean jobs and [`lean/Dockerfile`](../lean/Dockerfile) fix what they fetch as follows.

| Download | Fixed by |
|---|---|
| Lean toolchain, with `leanchecker` and the cache's unpacking program | SHA-256 of the release archive, checked before unpacking |
| `actions/checkout`, `actions/cache` | commit |
| Mathlib and the other packages' sources | commit, in [`lake-manifest.json`](../lean/lake-manifest.json); checked again by the package check |
| Mathlib's compiled files | no hash on the way; SHA-256 in `lean/packages.sha256`, checked before anything loads them |
| Debian base image (Dockerfile) | digest |
| Debian packages (Dockerfile) | apt's signature check only; versions are not fixed |
| The build of this project, restored from the Actions cache | **no hash.** Only a run on `main` writes it, and only the very same sources get it back |

The last line saves a build of about ten minutes. The statement lock and the kernel replay run on what is restored, so
a restored build cannot bring in a proof that the kernel refuses or a statement that is not recorded. It could differ
from what the sources would build; whoever can write the cache of `main` could make it do so.

## Time

The gates run in three jobs side by side: `statements` (with the package check's test), `axioms` and `replay`. Then
`build`, the check that `main` requires, passes only if all three did. Measured on a 4-processor x86-64 virtual machine
(Azure), in one run of all of them:

| Step | Time |
|---|---:|
| Fetch Mathlib's compiled files, check them, build the proofs | 9 min (3 min when the build is restored) |
| Statement lock, and its test with the package check's | 4.5 min + 7 min |
| Axiom check, and its test (both there before these gates) | 7.5 min + 16 min |
| Kernel replay, and its test | 3 min + 0.5 min |
| `replay.sh --fresh`, on a manual run only | 44 min, about 2 GB of memory |

So the slowest job, the axiom check's, took about 33 minutes there. That machine is slower than GitHub's runners seem to
be (the whole workflow before these gates took 11 to 19 minutes on GitHub), but the new workflow has not run on
GitHub yet.
