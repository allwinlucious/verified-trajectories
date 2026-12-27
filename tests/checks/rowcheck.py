"""Cases and rows, for the checkers that judge one row of a program for each case.

A case file holds `ID words...` rows and a result file `ID words...` rows. What the words mean is each checker's
business. Here is what they share: reading the cases, asking for exactly one right row a case, counting, and the command
line. It knows nothing of the programs.
"""
import multiprocessing
import os
import sys
from collections import Counter

from common import require, rows

# What a checker raises for a wrong row, or meets on one that is not formed as it should be.
WRONG = (AssertionError, ValueError, ArithmeticError, IndexError)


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


def judge(job):
    """(status, None) for a right row, (None, why) for a wrong one."""
    check_row, case_id, case, tokens = job
    try:
        if case is None:
            raise ValueError("unknown or repeated case")
        return check_row(case, tokens), None
    except WRONG as error:
        return None, f"{case_id}: {error}"


def check(cases, result_path, check_row, *, width=24, processes=False, chunk=8, also=()):
    """Judges every row of a result file and prints how many rows have each status.

    check_row(case, tokens) returns a status, or a tuple of them that are counted each, or raises one of WRONG. With
    processes the rows are judged side by side, `chunk` at a time, so check_row has to be a function of a module. `also`
    holds failures found elsewhere. True if there are cases, each has exactly one right row, and nothing failed."""
    left, jobs = dict(cases), []
    for _, (case_id, *tokens) in rows(result_path):
        jobs.append((check_row, case_id, left.pop(case_id, None), tokens))
    if processes:
        with multiprocessing.Pool(min(4, os.cpu_count() or 1)) as pool:
            verdicts = pool.map(judge, jobs, chunksize=chunk)
    else:
        verdicts = list(map(judge, jobs))
    failures = [why for _, why in verdicts if why] + [f"{case_id}: no result" for case_id in left] + list(also)
    counted = Counter()
    for status, why in verdicts:
        if not why:
            counted.update(status if isinstance(status, tuple) else (status,))
    for status, count in sorted(counted.items()):
        print(f"{status:{width}} {count}")
    print(f"{len(cases)} cases, {len(failures)} failures")
    for failure in failures[:20]:
        print(failure)
    return bool(cases) and not failures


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
