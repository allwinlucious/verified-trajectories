# Lean to AnTT, by Rattle's own translator

`lean_to_antt.sh THEOREMS_FILE WORK_DIR` builds AnTT, builds the Lean modules
that `lean/Trajectories.lean` imports one at a time (then `Trajectories`),
dumps only the listed theorems and everything they use (the `grh` shape in
`antt/mathlib/tools/run.sh`: `-i Mathlib -i Trajectories -r <name>`),
translates them over `tools/translate/base`, and checks them with
`antt/mathlib/tools/check.py`. That ends in `antt-core --kernel both`, refuses
any axiom besides `Prim.Axiom.ac`, `Prim.Axiom.lem` and the base's `eps`, and
prints `PASSED` only if both kernels check every item.

List one fully qualified theorem name per line from the imports of
`lean/Trajectories.lean`. Use a dotted name with only ASCII letters, digits,
underscores and apostrophes in each component. Blank lines and `#` comments
are ignored. The dump found all 126 names that `lean/scripts/CheckAxioms.lean` listed at the time of the trial.
The [trial](../../docs/lean-translator.md) translated and checked three.
[translated](../../translated/README.md) runs this tool on the theorems that two crates build
on (`translated/generate.sh`).

Run it in Docker (nothing is installed on the host):

```
docker build --platform linux/amd64 -t lean-to-antt:4.35.0 tools/lean_to_antt
docker run --rm --platform linux/amd64 \
  -v /path/to/rattle-src/antt:/src/antt:ro \
  -v "$PWD/lean":/src/lean \
  -v "$PWD/tools/lean_to_antt/theorems.txt":/theorems.txt:ro \
  -v "$PWD/tools/lean_to_antt/work":/work \
  -e JOBS=1 -e TASK_MEMORY=6GiB \
  lean-to-antt:4.35.0 /theorems.txt /work
```

or the compose file beside this README. Memory: Anthropic's largest run took
26 GiB at high parallelism; each thread may take up to 8 GiB for one
declaration, so `JOBS=1` is the only setting that plausibly fits this
machine's 7.8 GiB Docker VM. On a bigger host raise `JOBS` and
`TASK_MEMORY=8GiB`.

Outputs land in `WORK_DIR`: `check.log` (the verdict), `statements/`
(axioms, and for each theorem the statement as the kernels read it),
`left-out.tsv`, and the translated drafts under `out/draft`. The script locks
`WORK_DIR` before clearing earlier results and rejects a second run there
until reporting finishes.

Use a fresh `WORK_DIR` when switching AnTT source trees with preserved
timestamps (for example, when extracting an archive). Cargo can reuse old
kernel or translator binaries if the replacement sources look older.

Tests: `python3 tools/lean_to_antt/test_lean_to_antt.py` (input handling, and
the script's steps with stand-in tools; the end-to-end test is the script
itself, above).
