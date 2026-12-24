"""tests/check_repeat.py passes jobs that repeat and fails on every way of not repeating, and on a run that tests nothing."""
import threading
import time
import unittest
from unittest import mock

import check_repeat


def steady(text):
    def job():
        time.sleep(0.0002)  # long enough for two threads to be inside at once
        return text
    return job


class RepeatChecker(unittest.TestCase):
    def failures(self, jobs, **settings):
        return check_repeat.repeat(jobs, **{"threads": 6, "rounds": 2, **settings})[0]

    def test_jobs_that_repeat_pass(self):
        failures, overlaps = check_repeat.repeat([(f"job {i}", steady(bytes([i]) * 8)) for i in range(20)],
                                                 threads=6, rounds=2)
        self.assertEqual(failures, [])
        self.assertGreater(overlaps, 0)

    def test_an_answer_that_depends_on_earlier_calls_fails(self):
        calls = [0]
        lock = threading.Lock()

        def remembers():
            with lock:
                calls[0] += 1
                return bytes([calls[0] > 5]) * 8

        failures = self.failures([("a", steady(b"a")), ("remembers", remembers)])
        self.assertTrue(any(f.startswith("remembers: differs") for f in failures), failures)

    def test_an_answer_that_depends_on_the_thread_fails(self):
        main = threading.get_ident()
        failures = self.failures([("a", steady(b"a")), ("thread", lambda: bytes([threading.get_ident() == main]))])
        self.assertTrue(any(f.startswith("thread: differs on thread") for f in failures), failures)

    def test_one_changed_bit_fails_and_names_the_byte(self):
        flip = threading.Event()

        def late():
            return b"\x00" * 40 + (b"\x01" if flip.is_set() else b"\x00")

        def trigger():
            flip.set()
            return b"t"

        # `trigger` runs alone before any thread does, so every later `late` differs in byte 40.
        failures = self.failures([("late", late), ("trigger", trigger)])
        self.assertTrue(any(f.startswith("late: differs") and f.endswith("from byte 40") for f in failures), failures)

    def test_a_difference_right_away_fails(self):
        calls = [0]

        def alternates():
            calls[0] += 1
            return bytes([calls[0] % 2])

        failures = self.failures([("alternates", alternates), ("a", steady(b"a"))])
        self.assertIn("alternates: differs when called twice in a row", failures)

    def test_no_jobs_fails(self):
        self.assertEqual(self.failures([]), ["no jobs"])

    def test_a_duplicate_job_fails(self):
        self.assertEqual(self.failures([("a", steady(b"a")), ("a", steady(b"a"))]), ["duplicate job: a"])

    def test_a_job_without_bytes_fails(self):
        failures = self.failures([("empty", lambda: b""), ("a", steady(b"a"))])
        self.assertIn("empty: returned no bytes", failures)

    def test_one_thread_fails(self):
        self.assertEqual(self.failures([("a", steady(b"a"))], threads=1), ["fewer than two threads"])

    def test_a_job_that_raises_on_a_thread_fails(self):
        main = threading.get_ident()

        def breaks():
            if threading.get_ident() != main:
                raise OSError("gone")
            return b"x"

        failures = self.failures([("breaks", breaks), ("a", steady(b"a"))])
        self.assertTrue(any("OSError: gone" in f for f in failures), failures)

    def test_a_run_without_two_calls_at_once_fails(self):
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
        self.assertEqual(failures, ["no two calls were under way at the same time: nothing was tested on threads"])


class Kinds(unittest.TestCase):
    FULL = {"plan": (3, 4), "small": (2, 5), "axes": (4, 6), "controller": (2, 2), "stop": (1, 1),
            "refusal": (0, 9), "words": (0, 40)}

    def test_answers_and_refusals_of_every_kind_pass(self):
        self.assertEqual(check_repeat.one_sided(self.FULL), [])

    def test_a_kind_that_is_never_answered_fails(self):
        for kind in ("plan", "small", "axes", "controller", "stop"):
            counts = dict(self.FULL, **{kind: (0, 3)})
            self.assertIn(f"no job of the kind '{kind}' was answered", check_repeat.one_sided(counts))

    def test_a_missing_kind_fails(self):
        counts = dict(self.FULL)
        del counts["controller"]
        self.assertEqual(check_repeat.one_sided(counts), ["no job of the kind 'controller' was answered"])
        self.assertEqual(len(check_repeat.one_sided({})), 8)

    def test_refusals_that_are_all_answered_fail(self):
        for kind in ("refusal", "words", "axes"):
            counts = dict(self.FULL, **{kind: (7, 7)})
            self.assertIn(f"no job of the kind '{kind}' was refused", check_repeat.one_sided(counts))

    def test_counting_reads_the_first_result_code(self):
        todo = [("plan a", lambda: check_repeat.code(0) + b"x"), ("plan b", lambda: check_repeat.code(3)),
                ("stop a", lambda: check_repeat.code(0))]
        self.assertEqual(check_repeat.answered(todo), {"plan": (1, 2), "stop": (1, 1)})


if __name__ == "__main__":
    unittest.main()
