"""The text side of every solver program, which no proof covers: reading, printing, bad lines, --time-solver.

The binaries come from the Bazel build and are copied to build/bins; a program that is not there is skipped.
"""
import functools
import math
import resource
import struct
import subprocess
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from pathlib import Path

from common import PROGRAM

ROOT = Path(__file__).resolve().parents[1]
BINS = ROOT / "build" / "bins"

# program: (kind, numbers of a plain case, how many of them are read before the first free one)
PLAIN = {
    "velocity": ("fastest", "0 1 1 -1 0", 0),
    "position": ("position", "1 1 1 0 0", 0),
    "scurve": ("jerk", "0 1 1 1 0", 0),
    "position_jerk": ("position", "1 1 1 1 0", 0),
    "brake": ("brake", "0.1 0 1 1 1", 0),
    "velocity_state": ("vstate", "0 0 1 0 1 1", 0),
    "position_state": ("pstate", "1 0 0 1 1", 0),
    "position_jerk_state": ("pjstate", "1 0 0 1 1 1", 0),
    "position_jerk_general": ("pjgeneral", "1 0 0 0 0 1 1 1", 0),
    "multi_axis": ("together", "1 1 1 1 1", 1),
}
ZEROS = {"velocity": 3, "position": 5, "scurve": 5, "position_jerk": 7, "brake": 10, "velocity_state": 6,
         "position_state": 6, "position_jerk_state": 9, "position_jerk_general": 6, "multi_axis": 1}
TIMED = ("velocity", "position", "scurve", "position_jerk", "brake", "multi_axis")
CLOSED = ("velocity", "position", "scurve", "position_jerk", "brake")
# (program, the case that repeats a number, the output column that repeats it)
ECHO = (("velocity", "fastest {0} {0} 1 -1 0", 4), ("scurve", "jerk {0} {0} 1 1 0", 5),
        ("velocity_state", "vstate {0} 0 {0} 0 1 1", 6))


def no_core_dump():
    resource.setrlimit(resource.RLIMIT_CORE, (1, 1))  # with 0, a core_pattern that is a pipe still gets the dump


def binary(program):
    return BINS / PROGRAM.get(program, program)


def run(program, data, *args, **options):
    return subprocess.run([binary(program), *args], input=data, capture_output=True, timeout=60,
                          preexec_fn=no_core_dump, **options)


def programs(names=PLAIN):
    return [name for name in names if binary(name).exists()]


def each_program(names=PLAIN):
    """Runs a test once for every program that is there."""
    def wrap(test):
        @functools.wraps(test)
        def every(self):
            for program in programs(names):
                with self.subTest(program=program):
                    test(self, program)
        return every
    return wrap


def plain(program, case_id="z", first=None):
    """A case line, with its first free number replaced."""
    kind, numbers, skip = PLAIN[program]
    fields = numbers.split()
    if first is not None:
        fields[skip] = first
    return f"{case_id} {kind} {' '.join(fields)}"


@unittest.skipUnless(programs(), "no binaries in build/bins")
class Text(unittest.TestCase):
    def answer(self, program, data):
        done = run(program, data)
        self.assertEqual(done.returncode, 0, done.stderr[:300])
        return done.stdout.decode().splitlines()

    @each_program()
    def test_spacing_comments_and_line_ends(self, program):
        good = plain(program)
        row, = self.answer(program, good.encode())
        self.assertEqual(row.split()[:2], ["z", "ok"])
        for data in (good + "\n", good + "\r\n", good.replace(" ", "\t"), "  " + good.replace(" ", "   ") + " \n",
                     "\n \t\n" + good, "# comment\n#\n  # indented\n" + good, "#1 not a case\n" + good, "z" + " "*10**6 + good[2:]):
            self.assertEqual(self.answer(program, data.encode()), [row], data[:40])
        self.assertEqual(self.answer(program, b""), [])
        self.assertEqual(self.answer(program, f"{good}\n{good}\n".encode()), [row, row])
        name = "é" * 10**5
        self.assertEqual(self.answer(program, plain(program, name).encode()), [row.replace("z", name, 1)])

    @each_program()
    def test_every_binary64_value_is_a_case(self, program):
        refused = f"a ErrorInvalidInput{' 0' * ZEROS[program]}"
        for word in ("nan", "-NaN", "inf", "-inf", "Infinity", "1e400", "-1e400", "1e99999999999999999999",
                     "9" * 400):
            rows = self.answer(program, f"{plain(program, 'a', word)}\n{plain(program)}\n".encode())
            self.assertEqual(rows[0], refused, word)
            self.assertEqual(rows[1].split()[:2], ["z", "ok"])
        half = self.answer(program, plain(program, first="0.5").encode())
        for word in ("+0.5", ".5", "5e-1", "5E-1", "0" * 10**5 + ".5", "5" + "0" * 10**5 + "e-100001",
                     "0.5" + "0" * 10**5 + "1"):
            self.assertEqual(self.answer(program, plain(program, first=word).encode()), half, word[:20])
        nothing = self.answer(program, plain(program, first="0").encode())
        for word in ("0e999999999999999999999", "1e-99999999999999999999"):
            self.assertEqual(self.answer(program, plain(program, first=word).encode()), nothing, word)

    def test_decimals_are_read_to_the_nearest_and_printed_to_read_back(self):
        words = []
        with localcontext() as context:
            context.prec = 1200
            for x in (0.0, 5e-324, 1e-323, 2.225073858507201e-308, 2.2250738585072014e-308, 1.0, 1 - 2**-53, 2.0**53,
                      9007199254740994.0, 1e22, 1e23, 8.5e15, 256935605078309.62, 1.7976931348623155e308):
                low, high = Q(x), Q(math.nextafter(x, math.inf))
                middle = (low + high) / 2
                middle = Decimal(middle.numerator) / middle.denominator   # finite: the denominator is a power of 2
                last = Decimal((0, (1,), middle.as_tuple().exponent - 30))
                for value in (middle, middle - last, middle + last):
                    words += [str(value), f"-{value}", f"{value:.17e}", f"{value:.18e}",
                              f"{value:.767e}", f"{value:.768e}"]
                words += [repr(x), f"{x:.16e}", f"{x:.0e}"]
        # The largest value is reached from below its upper half unit; from there on a number is infinite.
        words += ["1.797693134862315807e308", "179769313486231580793728971405301e276"]
        for program, form, column in ECHO:
            if program not in programs():
                continue
            rows = self.answer(program, "".join(f"{i} {form.format(w)}\n" for i, w in enumerate(words)).encode())
            self.assertEqual(len(rows), len(words))
            for word, row in zip(words, rows):
                with self.subTest(program=program, word=word[:40]):
                    fields = row.split()
                    if math.isinf(float(word)):
                        self.assertEqual(fields[1], "ErrorInvalidInput")
                        continue
                    self.assertEqual(fields[1], "ok")
                    # Adding the zero change of velocity turns -0 into 0.
                    self.assertEqual(struct.pack("d", float(fields[column])), struct.pack("d", float(word) + 0.0))

    @each_program()
    def test_an_unreadable_line_gets_no_answer(self, program):
        """The programs stop there (the general one refuses the line and goes on); the rows before it stay."""
        good, short = plain(program), plain(program).rsplit(" ", 1)[0]
        first = self.answer(program, good.encode())[0]
        bad_lines = [short, "a", *(plain(program, "a", word) for word in
                                   ("1_0", "0x1p0", "1,0", "1f", "1.0d0", ".", "1e", "--1", "\0", "١"))]
        for bad in bad_lines:
            done = run(program, f"{good}\n{bad}\n{good}\n".encode())
            rows = done.stdout.decode().splitlines()
            if program == "position_jerk_general":
                self.assertEqual(rows, [first, f"{bad.split()[0]} ErrorInvalidInput 0 0 0 0 0 0", first], bad)
                self.assertEqual(done.returncode, 0)
            else:
                self.assertNotEqual(done.returncode, 0, bad)
                # multi_axis reads every case before it answers the first.
                self.assertEqual(rows, [] if program == "multi_axis" else [first], bad)
        self.assertNotEqual(run(program, b"\xff " + good[2:].encode()).returncode, 0)

    @each_program()
    def test_a_line_of_another_kind_or_with_a_column_too_many_is_not_answered(self, program):
        """The five closed-form programs once skipped what follows the last column, and one of them the kind."""
        numbers = PLAIN[program][1]
        for bad in (f"{plain(program)} 9", f"a other {numbers}"):
            for args in ((), ("--time-solver", "1")) if program in CLOSED else ((),):
                done = run(program, bad.encode(), *args)
                self.assertNotIn(b"ok", done.stdout, bad)
                if program in CLOSED:
                    self.assertNotEqual(done.returncode, 0, bad)

    @each_program()
    def test_a_reader_that_goes_away_is_an_error(self, program):
        with open("/dev/full", "wb") as full:
            done = subprocess.run([binary(program)], input=(plain(program) + "\n").encode() * 10, stdout=full,
                                  stderr=subprocess.PIPE, timeout=60, preexec_fn=no_core_dump)
        self.assertNotEqual(done.returncode, 0)

    @each_program(TIMED)
    def test_time_solver_answers_the_same_cases(self, program):
        """Its checksum is the sum of the durations of the rows, with a penalty for each row without a motion."""
        data = "\n".join((plain(program), "# skipped", plain(program, "b", "0.5"), plain(program, "c", "nan"),
                          plain(program, "d", "1e30"), "")).encode()
        total = 0.0
        for _, status, *fields in map(str.split, self.answer(program, data)):
            f = list(map(float, fields))
            if status != "ok":
                total -= {"velocity": 2, "position": 2, "scurve": 2, "brake": 0, "multi_axis": 0}.get(program, 1)
            elif program == "position_jerk":
                total += 4*f[0] + 2*f[1] + f[2]
            elif program == "brake":
                total += (f[0] + f[2]) + (f[4] + f[6])
            elif program == "multi_axis":
                total += f[1] + f[2] + f[3]
            else:
                total += f[0]
        word, cases, calls, seconds, checksum = run(program, data, "--time-solver", "3").stdout.decode().split()
        self.assertEqual((word, cases, calls), ("solver_time", "cases=4", "calls=12"))
        self.assertGreater(float(seconds.removeprefix("seconds=")), 0)
        self.assertAlmostEqual(float(checksum.removeprefix("checksum=")), 3 * total, delta=1e-12 * abs(total) * 3)
        for args in (("--time-solver",), ("--time-solver", "0"), ("--time-solver", "x"), ("--time-solver", "1", "2"),
                     ("--other",)):
            self.assertNotEqual(run(program, data, *args).returncode, 0, args)


if __name__ == "__main__":
    unittest.main()
