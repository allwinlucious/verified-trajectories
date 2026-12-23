# Working in this repository

- **Clean room.** The implementation in `rattle/` is written from `spec/` alone. Never read, copy or paraphrase
  Ruckig's source (or any other trajectory library's internals) while writing it. Ruckig is only a test
  oracle, used through its public API in `oracle/ruckig/`.
- **The spec is the contract.** A change in behavior starts as a change to `spec/`, with the reason written there.
  Disagreements found by `tests/check.py` are fixed in the spec or listed in it as known differences.
- **Never weaken a proof to make it pass:** no `sorry` in Lean (CI checks `#print axioms`), no `axiom` or
  unproved module in Rattle without saying so in the README's trust section.
- **Everything runs in Docker:** `docker compose run --rm py ...`, `docker compose run --rm -T ruckig`, and
  `lean/docker-compose.yml` for Lean. Rattle only runs on x86-64 Linux, so its builds go to a remote host
  (`jobs/`).
- Rattle's own agent skills are in `.claude/skills/` (`rattle`, `antt`).
- **Track progress in every commit that changes it:** add a milestone to `docs/status.toml` (the commit, a label, the
  cells it sets), run `docker compose run --rm py python tools/benchmark.py status`, add a line to the
  progress log (`docs/progress.md`), and add a plot when there is something to see.
