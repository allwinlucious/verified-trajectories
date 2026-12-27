# Working in this repository

- **Clean room.** What the library does is in `spec/motion.md` and, exactly, in the contracts (each crate's `specs/`,
  recorded in `statements/`); how it finds its answers is in `docs/math.md`. The implementation in `rattle/` is written
  from these alone. Never read, copy or paraphrase Ruckig's source (or any other trajectory library's internals) while
  writing it. Ruckig is only a test oracle, used through its public API in `tests/ruckig/`.
- **The spec is the contract.** A change in behavior starts as a change to `spec/motion.md`, with the reason written
  there. Disagreements found by `tests/checks/check.py` are fixed in the spec or listed in `docs/performance.md` as known
  differences.
- **One place for each fact.** A fact goes into `spec/motion.md`, a contract or a page of `docs/`, once. There are no
  NOTES files and no plans; open work is in the issues. A comment says only what the code cannot say and what is true
  now. CI refuses a new Markdown file and a notes file (`tests/unit/test_doc_links.py`).
- **Never weaken a proof to make it pass:** no `sorry` in Lean (CI checks `#print axioms`), no `axiom` or
  unproved module in Rattle without saying so in the README's trust section.
- **Everything runs in Docker:** `docker compose run --rm py ...`, `docker compose run --rm -T ruckig`, and
  `lean/docker-compose.yml` for Lean. Rattle only runs on x86-64 Linux: in the service `rattle`,
  elsewhere under emulation, or on a remote host (`tools/prove_job.sh`).
- Rattle's own agent skills are in `.claude/skills/` (`rattle`, `antt`).
- **Track progress in every commit that changes it:** add a milestone to `docs/data/status.toml` (the commit, a label, the
  cells it sets), run `docker compose run --rm py python tools/benchmark.py status`, add a line to the
  progress log (`docs/progress.md`), and add a plot when there is something to see.
