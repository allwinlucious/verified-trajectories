# What CI checks about the Lean proofs

[`.github/workflows/lean.yml`](../.github/workflows/lean.yml) builds [`lean/`](../lean/) and then runs three gates.
Each has a test that plants a fault and expects the gate to fail.

| Gate | It fails when | Its test |
|---|---|---|
| Statement lock, [`Statements.lean`](../lean/scripts/Statements.lean) | what a public theorem says, or a definition it rests on, differs from [`lean/statements.txt`](../lean/statements.txt) | [`test_statements.sh`](../lean/scripts/test_statements.sh): a stronger hypothesis, a changed definition under an unchanged theorem, a theorem added or removed, a package file with other bytes |
| Axiom check, [`CheckAxioms.lean`](../lean/scripts/CheckAxioms.lean) | a declaration uses `sorry` or an axiom beyond `propext`, `Classical.choice`, `Quot.sound` | [`test_check_axioms.sh`](../lean/scripts/test_check_axioms.sh) |
| Kernel replay, [`replay.sh`](../lean/scripts/replay.sh) | Lean's kernel refuses a declaration of a compiled `Trajectories` module | [`test_replay.sh`](../lean/scripts/test_replay.sh): a "proof" of `False` written into a compiled file past the kernel, and a source that was not compiled |

## The statement lock

`lean/statements.txt` holds, read from the compiled environment and not from the source text:

- every public theorem of the `Trajectories` modules with its statement, with the variables, instances and implicit
  arguments that Lean filled in;
- every `Trajectories` definition, structure and inductive type that these statements rest on, directly or through
  one another, with bodies and fields; and the statements of the lemmas that those bodies use;
- for each, a SHA-256 of the exact term, so that a change which the printed text does not show still changes the file;
- the toolchain, the commits of the packages, and one SHA-256 over the compiled package files that the proofs import.

A change of any of these fails CI until the file is rewritten, so it appears in the pull request's diff. To rewrite it:

```
cd lean
docker compose run --rm lean lake build
docker compose run --rm -e LEAN_STATEMENTS=update lean lake env lean scripts/Statements.lean
```

**It guarantees** that no statement changes without the record changing with it.

**It does not guarantee:**

- that a statement is the right one, matches `spec/`, or has hypotheses that can be met. Somebody has to read the diff;
  the gate only makes sure there is one. Nothing stops a weaker statement from being recorded.
- anything against an author who sets out to fool it. It is Lean code in this repository that runs on modules of this
  repository, and a change may edit the script or the workflow too; review those like the record.
- a record of what no public theorem rests on: proofs, unused definitions and unused private lemmas.
- the text of definitions from Lean, Mathlib and other packages. Their versions and compiled bytes are recorded, so a
  change shows as a changed pin or digest, not as a changed definition.
- anything about the Rattle contracts, which [`tools/statements.py`](../tools/statements.py) locks, or the
  agreement between the two.

It can also fail when nothing changed in meaning, for example when Lean names or elaborates a helper in another way.
Read the diff and record it.

## The kernel replay

`replay.sh` runs `leanchecker`, which every Lean toolchain from 4.28 on contains (it was `lean4checker` before), so
it has the repository's Lean version. It reads the compiled files and gives each declaration of the `Trajectories`
modules to the kernel again, without the elaborator or any tactic.

**It guarantees** that the compiled declarations of those modules type-check in the kernel, also ones that a
metaprogram, the option `debug.skipKernelTC` or a changed file put there without a check.

**It does not guarantee:**

- anything against a bug in the kernel. It is the same kernel as in the build, run again, not a second
  implementation; its own documentation calls it "not an external verifier".
- that what the modules import is sound. Mathlib and the other packages are taken as their compiled files say.
  `replay.sh --fresh` replays those too; CI does so only on a manual run with `fresh_replay` ticked.
- anything about `unsafe` and `partial` definitions, which it skips. No theorem can use them.
- anything about axioms, which it accepts (the axiom check refuses them), or about which statements are proved (the
  statement lock does that).

## Downloads

The Lean CI job and [`lean/Dockerfile`](../lean/Dockerfile) fix what they fetch as follows.

| Download | Fixed by |
|---|---|
| Lean toolchain, with `leanchecker` | SHA-256 of the release archive, checked before unpacking |
| `actions/checkout` | commit |
| Mathlib and the other packages' sources | commit, in [`lake-manifest.json`](../lean/lake-manifest.json) |
| Debian base image (Dockerfile) | digest |
| Debian packages (Dockerfile) | apt's signature check only; versions are not fixed |
| Mathlib's prebuilt compiled files (`lake exe cache get`) | **no hash at download**. The statement lock then compares the SHA-256 of those the proofs import with the recorded one |

The last line means: the files that were there when the record was made are trusted, and CI notices if it gets
others. It does not show that they were built from the pinned sources; `replay.sh --fresh` shows that the kernel
accepts them, not that. Files of the cache that the proofs do not import, such as JavaScript assets, are not compared.
