# Lean to AnTT, by Rattle's own translator

`lean_to_antt.sh THEOREMS_FILE WORK_DIR` builds AnTT, builds the Lean modules
that `lean/Trajectories.lean` imports one at a time (then `Trajectories`),
dumps only the listed theorems and everything they use (the `grh` shape in
`antt/mathlib/tools/run.sh`: `-i Mathlib -i Trajectories -r <name>`),
translates them over `tools/translate/base`, and checks them with
`antt/mathlib/tools/check.py`. That ends in `antt-core --kernel both`, refuses
any axiom besides `Prim.Axiom.ac`, `Prim.Axiom.lem` and the base's `eps`, and
prints `PASSED` only if both kernels check every item.

The theorem list is an input: one fully qualified name per line in the theorems
file, of any theorem that `lean/Trajectories.lean` reaches. Not all of them
have been translated and checked yet
([what has](../../docs/lean-translator.md)).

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
`left-out.tsv`, and the translated drafts under `out/draft`. A rerun removes
these first, so a failed run leaves no earlier verdict behind.

Tests: `python3 tools/lean_to_antt/test_lean_to_antt.py` (input handling, and
the script's steps with stand-in tools; the end-to-end test is the script
itself, above).
