# Spec: the library notices changed floating-point settings

Every proof assumes the settings with which Linux starts a program on x86-64: round to nearest, subnormals kept, every exception
masked. They are in the control word `MXCSR`, which belongs to **one thread**; a new thread takes over those of the one that starts it. Any code of the program can change it: a program that is linked
with `-ffast-math` starts with flush-to-zero and denormals-are-zero, and with older compilers a library built so turns them on as it is loaded; audio code does so for speed, and
`fesetround` changes the rounding. The stated bounds then hold no longer, and before this spec nothing noticed.

## The rule

- **Every function of the C interface checks the settings of its thread first,** before its pointers. Under wrong settings it returns
  `MOTION_FLOAT_SETTINGS` (9), leaves its outputs, the held motion and the controller as they were, and calls nothing else of the library.
  Before, it answered. Under the three other rounding modes 600 random inputs got answers within the bounds in a test, but nothing was proved of them.
- **One value is still written:** the functions with an output `joint` write `MOTION_NO_JOINT` to it, as they do after every error that is about no joint.
  Callers read it after an error, so it must not stay uninitialized.
- **The library never changes the settings.** It does not repair them either: they belong to the caller, whose own code may need
  them, and a repair for the length of a call would hide that the rest of the loop computes differently.
- C++, Python and Rust give the same answer: `motion::Error::float_settings`, `motion.FloatSettings`, and the number 9. It is the error of no joint. In C++ `motion::check` and
  `motion::check_axes` return a `Reason` and no error: their `rule` is then `motion::unanswered`, with the error in words as the `text`.
- **The settings come before every other error in the wrappers too:** before what the Python wrapper refuses by itself (an argument of the wrong type, shape or value, a question about a motion with a way back), and in C++ also for a
  `sample` of a plan without joints, which calls no function for a joint. One exception: C++'s
  `JointsOutput::states` returns `Error::invalid_input` for a container of another size without asking.

A refused `update` does not count as a cycle. The caller restores the settings (`_mm_setcsr`, `fesetenv(FE_DFL_ENV)`) and
calls again, or brakes by other means: `motion_controller_stop` is refused as well, because the bounds of the stop would not hold.

## Where: in every call

| Checked | Against it or for it |
|---|---|
| when a motion is planned and a controller is made or updated | A sample computes with floats too. The settings can change between two calls, and a plan made in one thread is sampled in another. |
| **in every call** | One rule without exceptions. It costs [about 1 to 3 ns](#what-it-costs), and a sample takes hundreds |

The check is in the crate `ffi`, so it covers what goes through the C interface: C, C++, Python and Rust. A Rattle program that uses
`motion` or `controller` directly starts with the default settings, which nothing in the Rattle language changes. The text programs of the solvers are such programs.

## How: by three sums

Rattle cannot read `MXCSR`: it has no `asm!` and no `core::arch`, and its proved machine code (`asm fn`) can only compute on its arguments, with no instruction for the
control word. A C function that reads it would be foreign code, whose contract is an axiom.
So the check computes three sums whose results depend on the settings and compares them. It is ordinary Rattle, without `unsafe`, axiom or unproved module.

| Sum | Default | Changed |
|---|---|---|
| `1 + 2⁻⁵³` | `1`: a tie goes to the even neighbor | upward: `1 + 2⁻⁵²` |
| `(1 + 2⁻⁵²) + 2⁻⁵³` | `1 + 2⁻⁵¹`: the same | downward and toward zero: `1 + 2⁻⁵²` |
| `2⁻¹⁰²³ + 2⁻¹⁰²⁴`, a sum of subnormal numbers that is subnormal | above 0 | flush-to-zero makes the sum 0; denormals-are-zero reads the terms, and in the comparison the sum, as 0 |

The third sum is exact. It takes two subnormal terms because the difference of two normal numbers that is subnormal costs some processors 30 ns.

The compiler must not do these sums itself: it knows the numbers, and would compute with the default rounding. Each sum has a term that went through `std::hint::black_box`,
of which an optimizer assumes nothing. That the sums are in the finished library is tested, not proved.

## What it costs

The library before and with the check in turn, on an Intel Xeon 2.30 GHz (cloud machine, 4 processors), 2026-12-26. Medians over the calls of
[`tools/cycle_speed.cpp`](../tools/cycle_speed.cpp) on the 6,488 cases of `tests/check_cycle_cost.py`, each call at its fastest of 5 passes, in three rounds:

| Call | Calls | Before | With the check |
|---|---:|---:|---:|
| `update` that follows | 200,598 | 1,243 to 1,253 ns | 1,244 to 1,250 ns |
| `update` after a protective stop | 71,480 | 1,125 to 1,133 ns | 1,121 to 1,132 ns |
| `sample` of a planned motion | 75,540 | 619 to 623 ns | 621 to 624 ns |
| `duration`, in 8 rounds of 10 passes | 1,259 | 459 to 473 ns | 459 to 473 ns |

In these the check is lost in the spread. In a first run of three rounds of 5 passes `duration` took 443 to 449 ns before and 456 to 500 ns with the check; the longer run above
did not show that difference again. One call repeated in a loop shows the check, as medians of six runs of each library in turn: `motion_plan` of one move takes 109.6 instead of 108.5 ns, a call that is refused for its
null pointer 9.6 instead of 8.1 ns, and `motion_duration` of one motion 251.9 instead of 248.6 ns. So the check costs about 1 to 3 ns.

## What a contract can say

Rattle's semantics has only the default settings, so within the logic the check always passes. That has two sides:

- **Proved: no false alarm.** The check's clause is `result ≡ true`. The contracts of the C functions did not change, and none of them
  allows the result 9. So under the default settings the library answers exactly as before.
- **Not provable: that wrong settings are noticed.** A check that always says yes meets the same clause. Nor can a clause say that a refused call
  changes nothing: in the logic there is no such call. A clause "if the result is 9, nothing changed" would be true of every program, so none is written.

What the logic cannot say is tested, on the finished library ([`tests/float_settings.c`](../tests/float_settings.c)): every C function under flush-to-zero, denormals-are-zero, both,
and each other rounding mode, with every byte of the outputs and of the control word compared, and the same calls again under the default settings.

## What is still assumed

- **Unmasked exceptions are not noticed by the check.** A program that unmasks one gets `SIGFPE` at the first operation that raises it, in the check or later, so it does not
  go on with a wrong number. The check itself raises "inexact" and "denormal operand"; with one of the two unmasked every call ends in the signal.
- **The settings do not change during a call.** They belong to the thread, so only a signal handler that changes them and does not restore them could do it; Linux restores them as a handler returns.
- **The sticky flags** of `MXCSR` are not settings. The check sets two of them, "inexact" and "denormal operand", as other arithmetic does.
- **The processor** does the three sums as x86-64 says. The precision control of the x87 unit does not matter: the library does not use that unit.
- **The caller looks at the result.** A program that ignores the code of a call goes on with the old output, as after every other error.
