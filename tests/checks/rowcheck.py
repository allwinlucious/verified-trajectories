"""Cases and rows, for the checkers that judge one row of a program for each case.

A case file holds `ID words...` rows and a result file `ID words...` rows. What the words mean is each checker's
business. Here is what they share: reading the cases, asking for exactly one right row a case, counting, and the command
line. It knows nothing of the programs.
"""
import sys

from common import require, rows


def read_cases(path, parse):
    """{id: parse(words)} of a case file. parse raises for words that it cannot read."""
    cases = {}
    for lineno, (case_id, *words) in rows(path, skip_input_comments=True):
        if case_id in cases:
            raise ValueError(f"{path}:{lineno}: repeated case {case_id}")
        cases[case_id] = parse(words)
    return cases


def read_answers(path, cases, width=None):
    """{id: words} of a result file that has to be whole: exactly one row for each case and no other, else ValueError.
    With width each row has that many columns, the id counted."""
    found = {}
    for lineno, (case_id, *words) in rows(path):
        require(case_id not in found, f"{path}:{lineno}: duplicate row {case_id}")
        require(case_id in cases, f"{path}:{lineno}: a row for no case, {case_id}")
        require(width is None or len(words) + 1 == width, f"{path}:{lineno}: expected {width} columns")
        found[case_id] = words
    require(found, f"{path}: no rows")
    missing = [case_id for case_id in cases if case_id not in found]
    require(not missing, f"{path}: {len(missing)} rows are missing, the first for {missing[0] if missing else ''}")
    return found


def command(usage, commands, *, asserts=True):
    """Runs the command that the arguments name: {name: (function, fewest arguments, most)}. A function that returns
    False fails the run; other arguments print the usage.

    asserts: the checker decides with assert, so -O would make it accept anything."""
    if asserts and not __debug__:
        sys.exit("the checkers decide with assert: run them without -O")
    name, *args = sys.argv[1:] or [""]
    function, fewest, most = commands.get(name, (None, 0, 0))
    if function is None or not fewest <= len(args) <= most:
        sys.exit(usage)
    sys.exit(1 if function(*args) is False else 0)
