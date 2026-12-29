"""tests/checks/check_cycle_cost.py passes rows that keep the promises and fails on each way of breaking one, and on a run that tests too little."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_cycle_cost
from check_cycle_cost import PARTS

CASES = """memory vector 64
loop-a follow 1 2 3
loop-b brake 1 2 3
read-a sample 1 2 3
way-back-fixed back 0 0 1 0 1 0 0 1 2 10 3
forged-0 words 1 2 3
halt-a stop 1 2 3
plan-a plan 1 2 3
share-0 share 1 2 3
share-start-0 share 1 2 3
led-a led 1 2 3
""" + "".join(f"away-{i} away 0 1 2 3 4 5 6 7 8 9\n" for i in range(1000))
KINDS = {"memory": "vector", "loop-a": "follow", "loop-b": "brake", "read-a": "sample", "way-back-fixed": "back", "forged-0": "words",
         "halt-a": "stop", "plan-a": "plan", "share-0": "share", "share-start-0": "share", "led-a": "led", **{f"away-{i}": "away" for i in range(1000)}}


def rows(change=None, drop=(), extra=()):
    """The rows of a run in which every promise holds, with `change(name, part, numbers)` applied to each."""
    out = []
    for name, kind in KINDS.items():
        for part in PARTS[kind]:
            if (name, part) in drop:
                continue
            n = dict(code="ok", calls=5, allocations=0, most=0, tried=0, limbs=0, exact=0, steps=0, usual=900, worst=4000)
            if part in check_cycle_cost.COUNTED:
                n.update(tried=7, limbs=3, exact=1)
            if part in check_cycle_cost.MOST_STEPS:
                n.update(steps=5000)
            if part == "way":
                n.update(calls=1, exact=int(name == "away-0"))
            if part == "share_jerk":
                n.update(usual=200)
            if part == "stop":
                n.update(tried=3)
            if part in check_cycle_cost.BACK:
                n.update(calls=(3 if "group" in part else 1)*(1 if "duration" in part else 3), usual=200)
            if part in ("vector", "plan"):
                n.update(allocations=1, most=1)
            if change:
                change(name, part, n)
            out.append(f"{name} {part} {n['code']} {n['calls']} {n['allocations']} {n['most']} {n['tried']} "
                       f"{n['limbs']} {n['exact']} {n['steps']} {n['usual']} {n['worst']}")
    return "\n".join(out + list(extra)) + "\n"


def set_in(part, **values):
    def change(name, this, n):
        if this == part:
            n.update(values)
    return change


class CycleCostChecker(unittest.TestCase):
    def failures(self, text, cases=CASES, pinned={}):
        return check_cycle_cost.check(cases, text, pinned)[0]

    def assert_fails(self, text, *words, cases=CASES, pinned={}):
        failures = self.failures(text, cases, pinned)
        self.assertTrue(failures, "the checker passed")
        for word in words:
            self.assertTrue(any(word in f for f in failures), (word, failures))

    def test_a_kind_of_arbitrary_words_that_is_never_answered(self):
        self.assert_fails(rows(), "share of kind 4: no case was answered", cases=CASES + "share-9 share 4 2 3\n")

    def test_rows_that_keep_the_promises_pass(self):
        failures, ran = check_cycle_cost.check(CASES, rows(), {})
        self.assertEqual(failures, [])
        self.assertEqual(len(ran["follow"]), 2)
        self.assertIn("| `follow` | 2 | 10 | 0 | 0 | 7 |", check_cycle_cost.summary(ran))

    def test_no_rows_fail(self):
        self.assert_fails("", "no rows")
        self.assert_fails("\n\n", "no rows")

    def test_no_cases_fail(self):
        self.assert_fails(rows(), "no cases", cases="")

    def test_a_missing_row_fails(self):
        for name, kind in KINDS.items():
            for part in PARTS[kind]:
                with self.subTest(name=name, part=part):
                    self.assert_fails(rows(drop={(name, part)}), f"{name} {part}: no row")

    def test_a_row_twice_fails(self):
        self.assert_fails(rows(extra=["loop-a follow ok 5 0 0 7 3 1 5000 900 4000"]), "loop-a follow: its row is there twice")

    def test_a_case_twice_fails(self):
        self.assert_fails(rows(), "case loop-a: there twice", cases=CASES + "loop-a follow 1 2 3\n")

    def test_a_row_that_no_case_asked_for_fails(self):
        self.assert_fails(rows(extra=["loop-z follow ok 5 0 0 7 3 1 5000 900 4000"]), "loop-z follow: a row that no case asked for")

    def test_a_line_that_is_no_row_fails(self):
        self.assert_fails(rows(extra=["Segmentation fault"]), "not a row of the program")
        self.assert_fails(rows(extra=["loop-a follow ok 5 0 0 7 0 0 0 900"]), "not a row of the program")

    def test_one_request_for_memory_fails_in_every_part_that_must_be_free(self):
        for part in sorted(check_cycle_cost.FREE):
            with self.subTest(part=part):
                self.assert_fails(rows(set_in(part, allocations=1, most=1)), f"{part}: 1 requests for memory")

    def test_stop_and_plan_may_ask_for_memory(self):
        self.assertEqual(self.failures(rows(set_in("stop", allocations=40, most=8))), [])
        self.assertEqual(self.failures(rows(set_in("plan", allocations=40, most=8))), [])

    def test_ways_back_on_exact_numbers_fail(self):
        def first(ways, **values):
            return lambda name, part, n: n.update(values) if part == "way" and int(name[5:]) < ways else None
        self.assertEqual(self.failures(rows(first(5, exact=1))), [])
        self.assert_fails(rows(first(6, exact=1)), "way: 6 of 5000 steps needed exact numbers")
        self.assertEqual(self.failures(rows(first(1, allocations=9, most=9))), [])
        self.assert_fails(rows(first(2, allocations=9, most=9)), "way: 2 of 1000 ways back asked for memory")
        self.assert_fails(rows(set_in("way", exact=0)), "way: no step was computed on exact numbers")

    def test_the_steps_of_a_way_back(self):
        infinite = check_cycle_cost.bits(float("inf"))
        for control, j, steps in ((0, 9, 5), (0, infinite, 3), (1, 9, 3)):
            self.assertEqual(check_cycle_cost.way_steps(f"away-0 away {control} 1 2 3 4 5 6 7 8 {j}".split()), steps)

    def test_a_way_back_that_is_refused_fails(self):
        self.assert_fails(rows(set_in("way", code="InvalidInput")), "away-1 way: InvalidInput, but this start has a way back")
        self.assert_fails(rows(set_in("way", code="within", calls=0)), "away-1 way: within, but this start has a way back", "away-1 way: no call was made")

    def test_a_counter_that_is_stuck_fails(self):
        self.assert_fails(rows(set_in("vector", allocations=0, most=0)), "a request for memory was not counted")

    def test_counts_over_the_proved_bounds_fail(self):
        self.assertEqual(self.failures(rows(set_in("cycle", tried=600, limbs=259))), [])
        self.assert_fails(rows(set_in("cycle", tried=601)), "601 words tried in one cycle")
        self.assert_fails(rows(set_in("after", limbs=260)), "an exact number of 260 limbs")
        self.assertEqual(self.failures(rows(set_in("group", tried=600, limbs=336))), [])
        self.assert_fails(rows(set_in("group", tried=601)), "601 words tried in one cycle")
        self.assert_fails(rows(set_in("share", limbs=337)), "an exact number of 337 limbs")

    def test_steps_over_the_proved_bounds_fail(self):
        for part, most in check_cycle_cost.MOST_STEPS.items():
            with self.subTest(part=part):
                self.assertEqual(self.failures(rows(set_in(part, steps=most))), [])
                self.assert_fails(rows(set_in(part, steps=most + 1)), f"{part}: {most + 1} steps in one call")
                self.assert_fails(rows(set_in(part, steps=0)), f"{part}: no call reported a step")
        self.assertEqual(self.failures(rows(set_in("stop", tried=279))), [])
        self.assert_fails(rows(set_in("stop", tried=280)), "280 words tried in one stop")

    def test_a_step_more_or_less_in_a_fixed_case_fails(self):
        (name, part), steps = next(iter(check_cycle_cost.PINNED.items()))
        cases = CASES + f"{name} words 1 2 3\n"

        def with_steps(n):
            return rows(extra=[f"{name} {p} ok 5 0 0 {f'7 3 1 {n}' if p == part else '0 0 0 0'} 900 4000" for p in PARTS["words"]])
        self.assertEqual(self.failures(with_steps(steps), cases, {(name, part): steps}), [])
        for wrong in (steps - 1, steps + 1):
            self.assert_fails(with_steps(wrong), f"{name} {part}: {wrong} steps in one call, not {steps}", cases=cases, pinned={(name, part): steps})

    def test_a_fixed_case_that_did_not_run_fails(self):
        for part in ("follow", "timed", "recycled"):
            with self.subTest(part=part):
                pinned = {("loop-a", part): 5000}
                self.assertEqual(self.failures(rows(), pinned=pinned), [])
                gone = {("loop-a", p) for p in PARTS["follow"] if part == "follow" or p == part}
                refused = rows(drop=gone, extra=[f"loop-a {part} InvalidInput 0 0 0 0 0 0 0 0 0"])
                self.assertEqual(self.failures(refused), [])
                self.assert_fails(refused, f"loop-a {part}: this fixed case did not run", pinned=pinned)
        # A run without the case, against the numbers that a real run is held to.
        failures = check_cycle_cost.check(CASES, rows())[0]
        self.assertEqual(len([f for f in failures if "did not run" in f]), len(check_cycle_cost.PINNED))

    def test_the_fixed_cases_are_among_the_cases(self):
        kinds, _, _ = check_cycle_cost.read_cases("\n".join(check_cycle_cost.cases()))
        for name, part in check_cycle_cost.PINNED:
            self.assertIn(part, PARTS[kinds[name]])

    def test_counts_that_were_never_reported_fail(self):
        for part in ("follow", "stop"):
            with self.subTest(part=part):
                self.assert_fails(rows(set_in(part, tried=0)), f"{part}: no call reported a word tried")

    def test_no_stop_among_the_cases_may_try_more_words(self):
        for line in check_cycle_cost.cases():
            name, kind, *words = line.split()
            if kind in ("stop", "brake"):
                with self.subTest(name=name):
                    a_max, j_max = (struct.unpack("<d", struct.pack("<Q", int(w)))[0] for w in (words[:-1] if kind == "stop" else words)[-2:])
                    self.assertTrue(0 < a_max < float("inf") and j_max > 0)

    def test_a_joint_loop_that_refuses_the_request_is_not_a_failure(self):
        refused = rows(set_in("joints", code="SpeedLimit", calls=0, usual=0, worst=0))
        self.assertEqual(self.failures(refused), ["joints: no case in which every call succeeded"])

        def one(name, part, n):
            if part == "joints" and name == "loop-b":
                n.update(code="Line", calls=0, usual=0, worst=0)
        self.assertEqual(self.failures(rows(one)), [])
        self.assert_fails(rows(set_in("joints", code="planned")), "loop-a joints: planned")
        self.assert_fails(rows(set_in("joints", calls=0)), "joints: no call was made")

    def test_a_run_without_a_shared_motion_at_its_start_fails(self):
        def one(name, part, n):
            if name == "share-start-0":
                n.update(limbs=0, exact=0)
        self.assert_fails(rows(one), "no shared motion was sampled at its start")

    def test_a_run_that_never_reached_the_exact_numbers_fails(self):
        for part in sorted(check_cycle_cost.COUNTED):
            with self.subTest(part=part):
                self.assert_fails(rows(set_in(part, limbs=0, exact=0)),
                                  f"{part}: no counted cycle reported an exact number")
        # One cycle in one case is enough, and the other parts need none.
        def only_once(name, part, n):
            if part == "follow" and name == "loop-b":
                n.update(limbs=0, exact=0)
        self.assertEqual(self.failures(rows(only_once)), [])
        self.assertEqual(self.failures(rows(set_in("sample", exact=0))), [])

    def test_answers_that_differ_from_the_counted_form_fail(self):
        self.assert_fails(rows(set_in("follow", code="differs")), "loop-a follow: differs")
        self.assert_fails(rows(set_in("cycle", code="differs")), "read-a cycle: differs")

    def test_an_update_that_planned_fails(self):
        self.assert_fails(rows(set_in("after", code="planned")), "loop-b after: planned")

    def test_a_motion_without_a_way_back_is_no_case_of_one(self):
        self.assert_fails(rows(set_in("group-back-sample", code="within")), "way-back-fixed group-back-sample: within")

    def test_a_joint_or_a_time_of_a_way_back_that_was_left_out_fails(self):
        for part, calls in zip(check_cycle_cost.BACK, (1, 3, 3, 3, 3, 9, 9, 9)):
            for wrong in {1, calls - 1, calls + 1} - {0, calls}:
                with self.subTest(part=part, calls=wrong):
                    self.assert_fails(rows(set_in(part, calls=wrong)), f"way-back-fixed {part}: {wrong} calls, not {calls}")

    def test_the_fixed_way_back_has_to_be_answered(self):
        more = CASES + "way-back-b back 0 0 1 0 1 0 0 1 2 10 3\n"
        other = [f"way-back-b {part} ok {calls} 0 0 0 0 0 0 200 4000" for part, calls in zip(check_cycle_cost.BACK, (1, 3, 3, 3, 3, 9, 9, 9))]
        self.assertEqual(self.failures(rows(extra=other), more), [])

        def refused(name, part, n):
            if part.startswith("group-back"):
                n.update(code="InvalidInput", calls=0, usual=0, worst=0)
        self.assert_fails(rows(refused, extra=other), *(f"way-back-fixed {part}: this fixed case was not answered" for part in check_cycle_cost.BACK[4:]), cases=more)
        self.assert_fails(rows(drop={("way-back-fixed", part) for part in check_cycle_cost.BACK}, extra=other), "way-back-fixed back-sample: this fixed case was not answered", cases=CASES.replace("way-back-fixed", "way-back-b"))

    def test_a_way_back_without_a_number_of_samples_fails(self):
        for line in ("way-back-fixed back", "way-back-fixed back 1 2 x", "way-back-fixed back 1 2 0", "way-back-fixed back 1 2 -3"):
            with self.subTest(line):
                self.assert_fails(rows(), "case way-back-fixed: no number of samples", cases=CASES.replace("way-back-fixed back 0 0 1 0 1 0 0 1 2 10 3", line))

    def test_a_fixed_case_that_is_refused_fails(self):
        def one(name, part, n):
            if name == "share-0":
                n.update(code="InvalidInput", steps=7761)
        self.assert_fails(rows(one), "share-0 share: InvalidInput, but this fixed case has an answer", pinned={("share-0", "share"): 7761})

    def test_a_read_in_seconds_without_enclosures_fails(self):
        for part, usual in (("share_sample", 3000), ("share_jerk", 600), ("group-back-sample", 3000)):
            with self.subTest(part):
                self.assert_fails(rows(set_in(part, usual=usual)), f"{part}: {usual} ns, over")

    def test_one_slow_read_in_seconds_fails(self):
        cases, one = CASES, rows()
        for name in ("share-1", "share-2", "share-costliest"):
            cases += f"{name} share 1 2 3\n"
            one += f"{name} share ok 5 0 0 7 3 1 5000 900 4000\n{name} share_sample ok 5 0 0 0 0 0 0 900 4000\n{name} share_jerk ok 5 0 0 0 0 0 0 30 4000\n"
        self.assertEqual(self.failures(one, cases), [])
        for name, part, usual, slow in (("share-costliest", "share_sample", 900, 90000), ("share-costliest", "share_jerk", 30, 90000),
                                        ("share-costliest", "share_jerk", 30, 50), ("share-1", "share_sample", 900, 4600), ("share-1", "share_jerk", 30, 1500)):
            with self.subTest(name=name, part=part, slow=slow):
                text = one.replace(f"{name} {part} ok 5 0 0 0 0 0 0 {usual} 4000", f"{name} {part} ok 5 0 0 0 0 0 0 {slow} 90000")
                self.assert_fails(text, f"{name} {part}: {slow} ns, over", cases=cases)
                self.assertTrue(all(f.startswith(f"{name} {part}: ") for f in self.failures(text, cases)))
        with self.subTest("a slow row of its own hides nothing"):
            text = one.replace("share-costliest share ok 5 0 0 7 3 1 5000 900 4000", "share-costliest share ok 5 0 0 7 3 1 5000 3000000 3000000")
            text = text.replace("share-costliest share_sample ok 5 0 0 0 0 0 0 900 4000", "share-costliest share_sample ok 5 0 0 0 0 0 0 360 4000")
            self.assertEqual(self.failures(text, cases), [])
            text = text.replace("share-costliest share_sample ok 5 0 0 0 0 0 0 360 4000", "share-costliest share_sample ok 5 0 0 0 0 0 0 36000 36000")
            text = text.replace("share-costliest share_jerk ok 5 0 0 0 0 0 0 30 4000", "share-costliest share_jerk ok 5 0 0 0 0 0 0 3000 4000")
            self.assertEqual(self.failures(text, cases), ["share-costliest share_sample: 36000 ns, over 10 times the 900 ns that its steps take",
                                                          "share-costliest share_jerk: 3000 ns, over 1 times the 900 ns of the median share"])
        with self.subTest("many steps of its own allow no more"):
            text = "\n".join(line.replace(" 5000 900 4000", " 1000 900 4000") if line.split()[1] == "share" else line for line in one.splitlines()) + "\n"
            text = text.replace("share-costliest share ok 5 0 0 7 3 1 1000 900 4000", "share-costliest share ok 5 0 0 7 3 1 7779 3000000 3000000")
            self.assertEqual(self.failures(text, cases), [])
            text = text.replace("share-costliest share_sample ok 5 0 0 0 0 0 0 900 4000", "share-costliest share_sample ok 5 0 0 0 0 0 0 50000 50000")
            self.assertEqual(self.failures(text, cases), ["share-costliest share_sample: 50000 ns, over 40 times the 900 ns of the median share"])

    def test_a_part_that_made_no_call_fails(self):
        self.assert_fails(rows(set_in("ended", calls=0)), "ended: no call was made")

    def test_a_part_in_which_nothing_succeeded_fails(self):
        self.assert_fails(rows(set_in("duration", code="InvalidInput")), "duration: no case in which every call succeeded")

    def test_a_refused_plan_needs_no_further_rows(self):
        text = rows(drop={("read-a", part) for part in PARTS["sample"]},
                    extra=["read-a sample InvalidInput 0 0 0 0 0 0 0 0 0"])
        cases = CASES + "read-b sample 1 2 3\n"
        text += "".join(f"read-b {part} ok 5 0 0 {'7 3 1 5000' if part == 'cycle' else '0 0 0 0'} 900 4000\n" for part in PARTS["sample"])
        self.assertEqual(self.failures(text, cases), [])

    def test_a_refused_stop_ends_its_case(self):
        text = rows(set_in("stop", code="InvalidInput"), drop={("loop-b", "after")})
        # Nothing is said of the rows that the refused stop left out: only that too little was tested.
        self.assertEqual(self.failures(text), ["after: no case in which every call succeeded",
                                               "stop: no case in which every call succeeded",
                                               "after: no call reported a step, so the steps were not tested",
                                               "after: no counted cycle reported an exact number, "
                                               "so the exact numbers were not tested"])

    def test_the_cases_name_each_kind_once_per_id(self):
        lines = check_cycle_cost.cases()
        kinds, _, failures = check_cycle_cost.read_cases("\n".join(lines))
        self.assertEqual(failures, [])
        self.assertEqual(len(kinds), len(lines))
        self.assertEqual(set(kinds.values()), set(PARTS))
        self.assertTrue(all(field.isdigit() for line in lines for field in line.split()[2:]), "a field that is no word")


if __name__ == "__main__":
    unittest.main()
