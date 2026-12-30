"""tests/checks/answers_digest.py: `compare` passes two equal files and fails on every way in which two builds can differ."""
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import answers_digest

A = "a" * 64
B = "b" * 64


class Compare(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def failures(self, before, after):
        (self.folder / "before.txt").write_text(before)
        (self.folder / "after.txt").write_text(after)
        return answers_digest.compare(self.folder / "before.txt", self.folder / "after.txt")

    def assert_fails(self, before, after, word):
        failures, _ = self.failures(before, after)
        self.assertTrue(any(word in f for f in failures), (word, failures))

    def test_equal_files_pass(self):
        text = f"plan a\t3\t4\t{A}\nstop b\t1\t1\t{B}\n"
        failures, summary = self.failures(text, text)
        self.assertEqual(failures, [])
        self.assertEqual(summary, "2 jobs of 5 calls, 4 of them answered with 0")

    def test_one_digest_that_differs_fails(self):
        self.assert_fails(f"plan a\t3\t4\t{A}\n", f"plan a\t3\t4\t{B}\n", "plan a: differs")

    def test_a_result_code_that_differs_fails(self):
        self.assert_fails(f"plan a\t3\t4\t{A}\n", f"plan a\t2\t4\t{A}\n", "plan a: differs")

    def test_a_job_in_one_file_only_fails(self):
        both = f"plan a\t3\t4\t{A}\n"
        self.assert_fails(both + f"stop b\t1\t1\t{B}\n", both, "stop b: only in")
        self.assert_fails(both, both + f"stop b\t1\t1\t{B}\n", "stop b: only in")

    def test_a_function_that_only_the_first_library_misses_is_counted(self):
        both, none, some = f"plan a\t3\t4\t{A}\n", "moves b\t0\t0\tmissing\n", f"moves b\t1\t3\t{B}\n"
        failures, summary = self.failures(both + none, both + some)
        self.assertEqual(failures, [])
        self.assertIn("1 jobs not compared", summary)
        self.assert_fails(both + some, both + none, "moves b: its function is missing in")
        self.assert_fails(both + none, both + none, "moves b: its function is missing in")
        for line in ("joints 0\t0\t0\tmissing\n", "moves b\t0\t3\tmissing\n"):  # no other job, and only without a call
            self.assert_fails(both + line, both + line.split("\t")[0] + f"\t1\t3\t{B}\n", "not a line of this tool")

    def test_a_job_twice_fails(self):
        text = f"plan a\t3\t4\t{A}\n"
        self.assert_fails(text, text + text, "'plan a' is there twice")

    def test_empty_files_fail(self):
        self.assert_fails("", "", "no job")
        self.assert_fails(f"plan a\t3\t4\t{A}\n", "\n", "no job")

    def test_a_line_that_is_no_digest_fails(self):
        self.assert_fails(f"plan a\t3\t4\t{A}\n", "Traceback (most recent call last):\n", "not a line of this tool")

    def test_write_gives_one_line_per_job_and_refuses_two_of_a_name(self):
        jobs = [("one", lambda: (b"x", (0, 1))), ("two", lambda: (b"y", (0,))), ("none", lambda: None)]
        out = io.StringIO()
        original = answers_digest.jobs
        answers_digest.jobs = lambda library: jobs
        try:
            answers_digest.write(None, out)
            jobs.append(("one", jobs[0][1]))
            with self.assertRaises(SystemExit):
                answers_digest.write(None, io.StringIO())
        finally:
            answers_digest.jobs = original
        lines = out.getvalue().splitlines()
        self.assertEqual([line.split("\t")[:3] for line in lines], [["one", "1", "2"], ["two", "1", "1"], ["none", "0", "0"]])


if __name__ == "__main__":
    unittest.main()
