# How the Rattle code is written: a clean room

Each crate in `rattle/` (one Bazel package per phase: `velocity/`, `position/`, …) is written by an AI agent that
starts fresh, without this project's history. It gets the spec, Rattle's documentation and the tools to check its work, and nothing about how
other libraries solve the problem. This page is its brief, so anyone can see what it was and wasn't given.

## What the agent gets

- Its phase's spec (for the first crate, [`spec/velocity-1dof.md`](../spec/velocity-1dof.md)), the only description
  of the problem.
- [`CLAUDE.md`](../CLAUDE.md), the rules of this repository.
- Rattle's two agent skills, [`rattle`](../.claude/skills/rattle/SKILL.md) and [`antt`](../.claude/skills/antt/SKILL.md),
  and Rattle's own repository at the pinned commit, for its guide, reference and examples.
- A compiler built by [`jobs/bootstrap_job.sh`](../jobs/bootstrap_job.sh), and two ways to prove: the `rattle` Docker
  service, locally, or [`jobs/prove_job.sh`](../jobs/prove_job.sh) on a remote x86-64 Linux host.
- The case generator and strict checker its spec names, to test the program.

## What the agent does not get

- Ruckig's source, or that of any other trajectory library. Ruckig is only run as a black box by the tests,
  after the code is written.
- The session that wrote the spec, which had read Ruckig's velocity code; that is why a fresh agent writes
  the code.

## The brief

> Implement `spec/velocity-1dof.md` in Rattle, in a crate in `rattle/`: the functions `fastest` and
> `with_duration` with contracts that state the spec's phase 1 guarantees, proofs that Rattle checks, and
> the binary `velocity` of the section "The program, for tests". Work from the spec, Rattle's skills and
> Rattle's repository only; do not look at any other trajectory library. Build and prove with
> `jobs/prove_job.sh` on the remote host, and iterate until the build passes with no unproved modules and
> no axioms of your own. Then run the binary on `tests/cases.py`'s cases and check it with `tests/check.py
> --strict`. Where the spec is ambiguous or can't be proved as written, stop and report it rather than
> weakening a contract.

Later crates get the same brief with their own spec, package and binary name. Several agents work at once, each in
its own package of the one Bazel workspace in `rattle/`, so the standard library is proved once.
