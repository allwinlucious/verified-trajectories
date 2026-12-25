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
    ensures each { Planned v0 vf a_max a_min result.0 }
    ensures only { specs.OnePlan v0 vf a_max a_min result.0 }
    ensures same { result.0 ≡ result.1 }
```

The body calls `velocity::motion::plan` twice. In Rattle's logic a call is not a function of its arguments (a
contract speaks of every run, and a run has choices), so none of the three is trivial:

| Clause | What it says |
|---|---|
| `each` | the first result meets `Planned`, the clause of `plan`: it is an answer of `plan`, not any value |
| `only` | `OnePlan`: every result that meets `Planned` for these inputs equals it. So the contract of `plan` admits one result per input, whatever program meets it |
| `same` | the second result equals the first |

All three are proved from the public contract of `plan` alone: `planned-unique` in
[`proofs/Unique.antt`](proofs/Unique.antt) says that two results that satisfy `Planned` for the same inputs are
equal. `too_long_twice` has the same three clauses for `too_long` (`Decides`, `OneAnswer`, `decided-unique`).

The results are compared as values of the program, and the model of an `f64` is its bits, so equal values are
equal bits.

**What the clauses do not say: how often the body calls.** They are about the pair returned. A body that calls
`plan` once and returns `(first, first)` meets all three, and `tests/pattern_refused.sh` keeps that body as a
trial that is accepted. That `plan_twice` makes two calls is read from its seven lines. Without `each` and
`only` the contract said less still: `(Err(InvalidInput), Err(InvalidInput))` met `same` alone.

This works because `Planned` allows one result. For a function whose contract has an allowance, the same theorem
needs a clause that gives the result as a function of the arguments, as `pick` has below.

## A count of steps (`src/counted.rt`)

`pick` and `search` have the bodies of `ramps::motion::pick` and `ramps::motion::search`. `search` also returns how
many numbers it tried. `python tests/search_probes.py compare` prints whether the texts still agree; it does not
fail when they differ, because the search of `ramps` may change.

| Clause | What it says |
|---|---|
| `pick`: `exact` | the probe and the next step are `specs.probe` and `specs.stride` of the arguments |
| `search`, unnamed | `Bracket`, the clause of the shipped search |
| `search`: `count` | the number returned is `specs.probes` of the bracket, the guess, the step and the word returned: one for each bracket of more than one word on the way to that word |
| `search`: `most` | the number is **at most 93**, for every bracket, guess and step that `search` accepts |
| `search`: `probes` | for all `n` and `k` with `Fits lo hi step n k`, the number is at most `specs.left lo hi guess step n k`: what the induction carries |
| `bracket`: `count`, `most` | the same from `(0, top)` with a first step of 1 |

`Fits lo hi step n k` says that the bracket is at most `2^n` wide and that the step reaches its cap of `2^59` after
`k` more eightfold steps. `left` is then one for a guess that is still inside, plus, while the step is smaller than
the bracket, `n + k + (hi - lo) / 2^59 + 1`, and afterwards `n`. Each probe lowers it
([`lemmas/Search.antt` of ramps](../ramps/lemmas/Search.antt): `descends-up`, `descends-down`): a midpoint lowers `n`, a growing step
lowers `k`, a step at the cap lowers the quotient, and a guess probe uses up the one. A bracket that `search`
accepts lies in `(0, top]` with `top / 2^59 rounded down to 8`, so it starts at no more than `1 + 63 + 20 + 8 + 1 = 93`
(`at-most-93`), which also keeps the count from overflowing.

**The count is what the program reports.** `count` and `most` bind the number returned to the mathematical count
for the word returned. They do not say that the body did only that much work. A body that tries every word of
the bracket in turn, and then works out by a second function the count that the rule would have taken to the
word it found, meets every clause. So **to trust the
number as a bound on work, read the body**: it has no loop, it adds one for each call of itself, and each call
does one `pick` and one test. Rattle's logic has no notion of a step, so no clause can say this; the reading is
what connects the theorem to running time.

**Which program the theorem is about.** The counted copy, not the shipped search. The shipped `Bracket` clause
allows more than one word when the test is not monotonic, so the copy's word cannot be proved equal to the
shipped one's from the contracts. The bound carries over to the shipped search by the texts being the same, which
is printed and not proved. It becomes a theorem about shipped code when `ramps::motion::search` itself returns
the count and its callers drop it; that edit waits for the branches that are changing the solvers.

The largest number of probes that occurs from `(0, top)` is 85 ([`tests/search_probes.py`](../../tests/search_probes.py)).
The proof gives away 8: it bounds the steps at the cap by `top / 2^59 = 8` where 4 occur, and it counts 63
halvings where 60 remain after the growing steps.

## Wrong programs that must be refused

[`tests/pattern_refused.sh`](../../tests/pattern_refused.sh) keeps them. Each trial changes the package in place,
runs `bazel run //determinism_and_steps:determinism_and_steps.dev`, checks at which goal the proofs fail, and puts
the sources back. A failing proof shows that the proofs as written do not fit the changed program; that no proof
could fit is the last column.

| Change | Fails at | Why no proof exists |
|---|---|---|
| `search` returns `rest.1` without adding one | `search`: `count` | the number would be one less than `specs.probes` |
| `search` returns a count of 0 | `search`: `count` | 0 is not `specs.probes` of a bracket of more than one word |
| `search` reports 1 for a bracket of one word | `search`: `count`, in the first branch | `specs.probes` is 0 there |
| `search` promises at most 84 | `search`: `most` | 85 probes occur ([`tests/search_probes.py`](../../tests/search_probes.py)) |
| `pick` grows its step fourfold | `pick`: `exact` | the step is not `specs.stride` |
| `pick` takes `lo + 1` where it took the midpoint | `pick`: `exact` | the probe is not `specs.probe` (and the search would be linear) |
| `plan_twice` makes its second call with `v0` and `vf` exchanged | `same` | the two profiles differ whenever `v0 ≠ vf` |
| `plan_twice` returns `InvalidInput` twice | `each` | `Planned` of `InvalidInput` is false for inputs that `plan` accepts |
| `too_long_twice` returns `false` twice | `each` | `false` claims `Short`, which is false for a change that takes longer than 7000 s |
| `too_long_twice` negates both answers | `each` | the same, in both directions |

And two that are **accepted**, each with its proof of `same` replaced by `refl`:

| Change | Why it meets the contract |
|---|---|
| `plan_twice` calls `plan` once and returns `(first, first)` | the clauses are about the pair returned |
| `too_long_twice` calls `too_long` once | the same |

Not tried, because it cannot be written in a few lines: the linear scan of the paragraph on the count above.

## Not here

- No clause says that `search`'s count is ever as large as 85; the model in `tests/search_probes.py` does.
- Nothing about the work of one probe: the exact arithmetic inside is called as it is, and the length of its numbers
  is not bounded ([spec](../../spec/determinism-and-running-time.md#the-size-of-the-numbers)).
- `plan_twice` compares two calls in one program. Two runs of a binary, or two processes, are covered only through
  what the semantics say of a call: every run of it meets the contract.
