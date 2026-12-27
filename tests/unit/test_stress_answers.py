"""How the stress runs read a program's output: every case has to be answered once, and nothing else said."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "random"))
from stress import answers  # noqa: E402


class Answers(unittest.TestCase):
    def ask(self, body, cases=4):
        """What `answers` makes of a program that runs `body` for the ids i of its input."""
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder) / "program"
            program.write_text(f"#!{sys.executable}\nimport sys\nfor i in [x.split()[0] for x in sys.stdin]:\n    {body}\n")
            program.chmod(0o755)
            return answers(str(program), [f"{i} case" for i in range(cases)], 30)[:2]

    def test_one_answer_each(self):
        self.assertEqual(self.ask("print(i, 'ok', 1)"), ({str(i): ["ok", "1"] for i in range(4)}, {}))

    def test_two_answers_to_one_case(self):
        rows, lost = self.ask("print(i, 'ok', 1); i == '2' and print(i, 'ok', 2)")
        self.assertEqual((sorted(rows), lost), (["0", "1", "3"], {"2": "malformed"}))

    def test_answers_to_no_case_and_blank_lines(self):
        for extra in ("print('77 ok 1')", "print()"):
            rows, lost = self.ask(f"print(i, 'ok', 1); i == '1' and {extra}")
            self.assertEqual((sorted(rows), lost), (["0", "2", "3"], {"1": "malformed"}))

    def test_a_missing_answer(self):
        self.assertEqual(self.ask("i == '3' or print(i, 'ok', 1)")[1], {"3": "malformed"})


if __name__ == "__main__":
    unittest.main()
