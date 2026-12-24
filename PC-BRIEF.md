# Task: native x86-64 check of main
Sent by the lead Claude session on the Mac, with the owner's OK (given 2026-12-24). The Mac only has emulated
x86-64; this machine is the first native one. Read CLAUDE.md first. Branch: pc/native-check (current folder).

1. Build every Rattle crate natively with proofs (run everything in Docker), then run CI's checks and all tests,
   including the exact checkers on the binaries and tools/release checks if present on main.
2. Run the Lean build and the axiom check.
3. Time every solver and the library natively (no emulation), at least 5 runs each; update the benchmark numbers in
   docs where they are stated, saying which machine measured them.
4. Fix what fails, if the fix is small and weakens no contract or proof. Report anything larger instead.

Rules: commit with the same author as `git log -1 --no-merges --format='%an <%ae>'`, no attribution lines, never push,
never write "our", "ours" or "we", never read Ruckig's source (public API only). Do not stop or remove anything you
did not start. Remove your containers when done. Keep token use low.
When finished (or stuck), write PC-REPORT.md (what passed, what failed, timings, what was NOT done) and commit it.
