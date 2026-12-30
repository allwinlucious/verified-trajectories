"""tests/checks/check_repeat.py passes jobs that repeat and fails on every way of not repeating, and on a run that tests too little."""
import random
import struct
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_repeat


def steady(text, codes=(0,)):
    def job():
        time.sleep(0.0002)  # long enough for two threads to be inside at once
        return text, codes
    return job


class RepeatChecker(unittest.TestCase):
    def failures(self, jobs, **settings):
        return check_repeat.repeat(jobs, **{"threads": 6, "rounds": 2, **settings})[0]

    def test_jobs_that_repeat_pass(self):
        failures, overlaps, first = check_repeat.repeat(
            [(f"job {i}", steady(bytes([i]) * 8)) for i in range(20)], threads=6, rounds=2)
        self.assertEqual(failures, [])
        self.assertGreater(overlaps, 0)
        self.assertEqual(first["job 3"], (b"\x03" * 8, (0,)))

    def test_an_answer_that_depends_on_earlier_calls_fails(self):
        calls = [0]
        lock = threading.Lock()

        def remembers():
            with lock:
                calls[0] += 1
                return bytes([calls[0] > 5]) * 8, (0,)

        failures = self.failures([("a", steady(b"a")), ("remembers", remembers)])
        self.assertTrue(any(f.startswith("remembers: differs") for f in failures), failures)

    def test_an_answer_that_depends_on_the_thread_fails(self):
        main = threading.get_ident()
        failures = self.failures([("a", steady(b"a")),
                                  ("thread", lambda: (bytes([threading.get_ident() == main]), (0,)))])
        self.assertTrue(any(f.startswith("thread: differs on thread") for f in failures), failures)

    def test_one_changed_bit_fails_and_names_the_byte(self):
        flip = threading.Event()

        def late():
            return b"\x00" * 40 + (b"\x01" if flip.is_set() else b"\x00"), (0,)

        def trigger():
            flip.set()
            return b"t", (0,)

        # `trigger` runs alone before any thread does, so every later `late` differs in byte 40.
        failures = self.failures([("late", late), ("trigger", trigger)])
        self.assertTrue(any(f.startswith("late: differs") and f.endswith("from byte 40") for f in failures), failures)

    def test_a_result_code_that_changes_fails_even_with_equal_bytes(self):
        main = threading.get_ident()
        failures = self.failures([("a", steady(b"a")),
                                  ("code", lambda: (b"same", (0 if threading.get_ident() == main else 3,)))])
        self.assertTrue(any(f.startswith("code: differs on thread") for f in failures), failures)

    def test_a_difference_right_away_fails(self):
        calls = [0]

        def alternates():
            calls[0] += 1
            return bytes([calls[0] % 2]), (0,)

        failures = self.failures([("alternates", alternates), ("a", steady(b"a"))])
        self.assertIn("alternates: differs when called twice in a row", failures)

    def test_no_jobs_fails(self):
        self.assertEqual(self.failures([]), ["no jobs"])

    def test_a_duplicate_job_fails(self):
        self.assertEqual(self.failures([("a", steady(b"a")), ("a", steady(b"a"))]), ["duplicate job: a"])

    def test_a_job_without_bytes_or_without_a_result_code_fails(self):
        failures = self.failures([("empty", lambda: (b"", (0,))), ("silent", lambda: (b"x", ())), ("a", steady(b"a"))])
        self.assertIn("empty: returned no bytes", failures)
        self.assertIn("silent: returned no result code", failures)

    def test_one_thread_fails(self):
        self.assertEqual(self.failures([("a", steady(b"a"))], threads=1), ["fewer than two threads"])

    def test_a_job_that_raises_on_a_thread_fails(self):
        main = threading.get_ident()

        def breaks():
            if threading.get_ident() != main:
                raise OSError("gone")
            return b"x", (0,)

        failures = self.failures([("breaks", breaks), ("a", steady(b"a"))])
        self.assertTrue(any("OSError: gone" in f for f in failures), failures)

    def test_a_run_without_two_jobs_at_once_fails(self):
        class Inline:
            """A thread that runs when it is started, so no two of them run together."""

            def __init__(self, target, args):
                self.target, self.args = target, args

            def start(self):
                self.target(*self.args)

            def join(self):
                pass

        class Open:
            def wait(self):
                pass

        with mock.patch.object(check_repeat.threading, "Thread", Inline), \
                mock.patch.object(check_repeat.threading, "Barrier", lambda parties: Open()):
            failures = self.failures([("a", steady(b"a")), ("b", steady(b"b"))])
        self.assertEqual(failures, ["no two jobs were under way at the same time: nothing was tested on threads"])


class Kinds(unittest.TestCase):
    FULL = {"plan": (3, 4), "small": (2, 5), "axes": (4, 6), "joints": (3, 5), "loop": (1, 2), "controller": (2, 2), "stop": (1, 1),
            "open": (2, 6), "halt": (5, 5), "sided": (2, 3), "group": (4, 4), "refusal": (0, 9), "words": (0, 40)}

    def test_answers_and_refusals_of_every_kind_pass(self):
        self.assertEqual(check_repeat.one_sided(self.FULL), [])

    def test_a_kind_in_which_no_job_fully_succeeds_fails(self):
        for kind in ("plan", "open", "small", "axes", "joints", "loop", "controller", "stop", "halt", "sided", "group"):
            counts = dict(self.FULL, **{kind: (0, 3)})
            self.assertIn(f"in no job of the kind '{kind}' did every call succeed", check_repeat.one_sided(counts))

    def test_a_missing_kind_fails(self):
        counts = dict(self.FULL)
        del counts["controller"]
        self.assertEqual(check_repeat.one_sided(counts), ["in no job of the kind 'controller' did every call succeed"])
        self.assertEqual(len(check_repeat.one_sided({})), 16)

    def test_refusals_that_are_all_answered_fail(self):
        for kind in ("refusal", "words", "open", "axes", "joints"):
            counts = dict(self.FULL, **{kind: (7, 7)})
            self.assertIn(f"no job of the kind '{kind}' was refused", check_repeat.one_sided(counts))

    def test_a_job_counts_only_when_every_call_succeeded(self):
        first = {"controller a": (b"x", (0, 0, 0, 0)),
                 "controller b": (b"x", (0, 4, 4, 4)),   # the start succeeded, no update did
                 "controller c": (b"x", (0, 0, 0, 2)),
                 "plan a": (b"x", (0,)), "plan b": (b"x", (3,))}
        self.assertEqual(check_repeat.answered(first), {"controller": (1, 3), "plan": (1, 2)})
        only_starts = {"controller b": (b"x", (0, 4, 4, 4)), "controller c": (b"x", (0, 0, 0, 2))}
        self.assertIn("in no job of the kind 'controller' did every call succeed",
                      check_repeat.one_sided(check_repeat.answered(only_starts)))

    def test_a_record_keeps_codes_and_bytes_in_order(self):
        record = check_repeat.Record()
        self.assertEqual(record.call(0, b"ab", b"c"), 0)
        self.assertEqual(record.call(7), 7)
        self.assertEqual(record.done(), (b"\x00\x00\x00\x00abc\x07\x00\x00\x00", (0, 7)))


class Unread(unittest.TestCase):
    """A joint without a jerk limit, in velocity control, so with four numbers that are not read."""
    MADE = check_repeat.motion._request((0.0, 0.0, 0.0), (0.0, 1.0, 0.0), 1.0, 1.0, float("inf"), "velocity")

    def failures(self, read, kinds=check_repeat.UNREAD, looped=True):
        """Of a library that answers with what `read` takes from its input, and refuses every second input."""
        inputs = [(kind, type(self.MADE).from_buffer_copy(self.MADE)) for kind in kinds for _ in range(2)]
        refused = {id(made) for _, made in inputs[1::2]}

        def answer(made, rng):
            return bytes(read(check_repeat.junk(rng, made))), (0,), id(made) not in refused, looped
        return check_repeat.unread(answer, inputs)[0]

    def test_a_library_that_reads_only_what_it_should_passes(self):
        self.assertEqual(self.failures(lambda made: struct.pack("<4d", made.current.v, made.target.v, made.limits.a_max, made.limits.j_max)), [])

    def test_a_library_that_reads_another_field_fails(self):
        for part, name in (("current", "a"), ("target", "p"), ("limits", "v_max"), ("limits", "v_min")):
            failures = self.failures(lambda made: struct.pack("<d", getattr(getattr(made, part), name)))  # noqa: B023
            self.assertTrue(any("change the answer" in f for f in failures), (part, name))

    def test_a_missing_kind_or_a_loop_that_never_succeeds_fails(self):
        self.assertEqual(self.failures(lambda made: b"x", kinds=check_repeat.UNREAD[1:]), ["of the 0 inputs 'late' 0 have a plan and 0 a loop that succeeds"])
        self.assertEqual(len(self.failures(lambda made: b"x", looped=False)), len(check_repeat.UNREAD))

    def test_the_acceleration_of_a_joint_on_a_line_beside_another_stays(self):
        line = check_repeat.motion.Joint((0.0, 0.0, 0.5), (1.0, 0.0, 0.0), 1.0, 1.0, mode="line")
        for count in (1, 2):
            made = check_repeat.motion._requests([line] * count)
            same = all(one.current.a == 0.5 for n in range(20) for one in check_repeat.junk(random.Random(n), made))
            self.assertEqual(same, count == 2)


if __name__ == "__main__":
    unittest.main()
