# Proved Rattle control loop calling C++ — trial

A proved Rattle `main` runs a 1,000,000-step loop in one process and calls two C++ functions
through the C ABI:

- `tools/bindings_trial/verified_loop/src/main.rt`: the proved loop and its two clause-free
  `safe`/`#[total]` `extern "C"` declarations. It validates each returned state with
  velocity's `run_case` before `fastest`, then sends the profile.
- `loop.cpp`: the two C++ functions (`read_state(step) -> State { start, target }` and
  `send_result(step, a, t)`), with `VERIFIED_LOOP_BAD_INPUT=1`/`n` hooks for out-of-range
  and NaN runtime checks. The callbacks use memory only. C++ prints the three saved
  samples at normal process exit.
- `proofs/Invariants.antt`: the loop invariant and decreasing measure.
- `negative/unvalidated.rt`: the unvalidated variant that fails the theorem.
- `BUILD.bazel`: `rattle_binary(name = "verified_loop", axioms = [...], cc_deps = [...],
  deps = ["@rattle//library/std"], o3 = True)`.
- `bench.py`: wall-clock timing of 1,000,000-step valid runs and one-step invalid runs.
- `run.sh`: waits for a gap with no `rattle-run` container, stages a private Bazel workspace
  (copying `rattle/velocity/src/motion.rt`, its specs and proofs, renaming only
  `Rattle.velocity` to `Rattle.verified_loop` for the crate namespace), builds and proves
  with Bazel, runs the valid/invalid/negative cases, benchmarks and removes its workspace.

Run only one trial at a time. The quiet period cannot prevent simultaneous launches
from sharing the Bazel cache or overwriting the same results.

The default compiler checkout is `build/rattle-src` under the repository root. In a
worktree, set `RATTLE_SRC` to the absolute path of the checkout containing `rattle/`.

Everything runs in Docker (the x86-64 `rattle` service); generated outputs go to the ignored
`tools/bindings_trial/build/verified_loop/` folder. See the section in
`docs/calling-from-python-and-cpp.md` for the verdict output, axiom list, negative cases,
measured per-step cost, and what is covered versus trusted.
