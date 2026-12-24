# determinism_and_steps: the pattern for two proofs

Nothing here is shipped: the crate is not a dependency of `motion`, `controller` or `ffi`, and no part of it is in
`libmotion.so`. It shows, on two small parts, how the two properties of
[spec/determinism-and-running-time.md](../../spec/determinism-and-running-time.md) are stated and proved, so that
the shipped crates can follow. It edits no solver.

`bazel build //determinism_and_steps` checks every proof; there are no axioms and no unproved modules.

## The same bits again (`src/repeat.rt`)

```rattle
pub fn plan_twice(v0: f64, vf: f64, a_max: f64, a_min: f64) -> (Result<Profile, Error>, Result<Profile, Error>)
    requires { Inputs v0 vf a_max a_min }
    ensures same { result.0 ≡ result.1 }
```

The body calls `velocity::motion::plan` twice. In Rattle's logic a call is not a function of its arguments (a
contract speaks of every run, and a run has choices), so `same` is a real statement. It is proved from the public
contract of `plan` alone: `planned-unique` in [`proofs/Unique.antt`](proofs/Unique.antt) says that two results
that satisfy `Planned` for the same inputs are equal. `too_long_twice` does the same for `too_long`.

The results are compared as values of the program, and the model of an `f64` is its bits, so equal values are
equal bits.

This works because `Planned` allows one result. For a function whose contract has an allowance, the same theorem
needs a clause that gives the result as a function of the arguments, as `pick` has below.

## A count of steps (`src/counted.rt`)

`pick` and `search` have the bodies of `ramps::motion::pick` and `ramps::motion::search`. `search` also returns how
many numbers it tried. [`tests/test_search_probes.py`](../../tests/test_search_probes.py) compares the texts with
the shipped ones and fails when they differ.

| Clause | What it says |
|---|---|
| `pick`: `exact` | the probe and the next step are `specs.probe` and `specs.stride` of the arguments |
| `search`, unnamed | `Bracket`, the clause of the shipped search |
| `search`: `count` | the number returned is `specs.probes` of the bracket, the guess, the step and the word returned: one for each bracket of more than one word on the way to that word |
| `search`: `probes` | for all `n` and `k` with `Fits lo hi step n k`, the number is at most `specs.left lo hi guess step n k` |
| `bracket`: `count`, `probes` | from `(0, top)` with a first step of 1: the number is the number of probes, and it is **at most 93** |

`Fits lo hi step n k` says that the bracket is at most `2^n` wide and that the step reaches its cap of `2^59` after
`k` more eightfold steps. `left` is then one for a guess that is still inside, plus, while the step is smaller than
the bracket, `n + k + (hi - lo) / 2^59 + 1`, and afterwards `n`. Each probe lowers it
([`proofs/Probes.antt`](proofs/Probes.antt): `descends-up`, `descends-down`): a midpoint lowers `n`, a growing step
lowers `k`, a step at the cap lowers the quotient, and a guess probe uses up the one. From `(0, top)` it starts at
`1 + 63 + 20 + 8 + 1 = 93`. For any bracket and step that `search` accepts it starts at no more than 101, which is
what keeps the count from overflowing.

**What this is a theorem about.** The counted copy, not the shipped search. The shipped `Bracket` clause allows
more than one word when the test is not monotonic, so the copy's word cannot be proved equal to the shipped one's
from the contracts. The bound carries over to the shipped search by the texts being the same, which a test checks
and no proof does. It becomes a theorem about shipped code when `ramps::motion::search` itself returns the count
and its callers drop it; that edit waits for the branches that are changing the solvers.

The largest number of probes that occurs from `(0, top)` is 85 ([`tests/search_probes.py`](../../tests/search_probes.py)).
The proof gives away 8: it bounds the steps at the cap by `top / 2^59 = 8` where 4 occur, and it counts 63
halvings where 60 remain after the growing steps.

## Wrong programs that must be refused

Each was tried on 2026-12-24 by editing the crate, running
`bazel run //determinism_and_steps:determinism_and_steps.dev`, and undoing the edit. All seven were refused, and the
unchanged crate passed afterwards. A refusal shows that the proofs as written do not fit the edited program; that
no proof could fit is argued in the last column.

| Edit | What the check said | Why no proof exists |
|---|---|---|
| `search` returns `rest.1` without adding one | the answer to `count` has `rest-field-1 + 1` where `rest-field-1` is expected | the count would be one less than `specs.probes` |
| `search` returns a count of 0 | the answers to `count` and `probes` do not fit | 0 is not `specs.probes` of a bracket of more than one word |
| `bracket` promises at most 84 | `omega`: "the goal fails, at `known.search.result.1` = 85" | 85 probes occur ([`tests/search_probes.py`](../../tests/search_probes.py)) |
| `pick` grows its step fourfold | goal `returns-clause-exact` is not proved | the step is not `specs.stride` |
| `pick` takes `lo + 1` where it took the midpoint | goal `returns-clause-exact` is not proved | the probe is not `specs.probe` (and the search would be linear) |
| `plan_twice` makes its second call with `v0` and `vf` exchanged | the answer to `same` has `known.args.v0` where `known.args.vf` is expected | the two profiles differ whenever `v0 ≠ vf` |
| `too_long_twice` negates its second answer | the fact that the answer to `same` uses has another name | `true ≡ false` has no proof |

The last one was refused for a reason that says little: the edit renamed a fact. It was not tried with the proof
adapted.

## Not here

- No clause says that `bracket`'s count is ever as large as 85; the model in `tests/search_probes.py` does.
- Nothing about the work of one probe: the exact arithmetic inside is called as it is, and the length of its numbers
  is not bounded ([spec](../../spec/determinism-and-running-time.md#the-size-of-the-numbers)).
- `plan_twice` compares two calls in one program. Two runs of a binary, or two processes, are covered only through
  what the semantics say of a call: every run of it meets the contract.
