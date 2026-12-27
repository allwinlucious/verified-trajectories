#!/usr/bin/env python3
"""The last job of a workflow, which the protection of main asks for: fails unless every other job passed.

    all_passed.py WORKFLOW_FILE LAST_JOB

NEEDS is GitHub's `toJSON(needs)`. A job that failed, was cancelled or was skipped fails this one, and so does a job of
the workflow that `needs` leaves out. tests/unit/test_all_passed.py shows it for each.
"""
import json
import os
import re
import sys
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parent / "workflows"


def jobs(workflow, last):
    """The names of all jobs but this one. Whatever else stands where a name does is refused, as it could be a job too."""
    text = (WORKFLOWS / workflow).read_text()
    lines = re.findall(r"^ {0,2}[^ #\n].*", text[text.index("\njobs:\n") + len("\njobs:\n"):], re.M)
    names = [line.strip().removesuffix(":") for line in lines]
    for line, name in zip(lines, names):
        if not re.fullmatch(r"[\w-]+", name) or line != f"  {name}:":
            sys.exit(f"::error::{workflow}: {line!r} is not the plain name of a job")
    return [name for name in names if name != last]


def faults(workflow, names, needs):
    """What keeps this run from having passed, a line for each job."""
    results = {name: needs.get(name, {}).get("result", "not in `needs`") for name in names}
    lines = [f"{name}: {result}" for name, result in results.items() if result != "success"]
    lines += [f"{name}: {it.get('result')}, and not a job of {workflow}" for name, it in needs.items() if name not in names]
    return lines if names else ["no job found"]


if __name__ == "__main__":
    workflow, last = sys.argv[1:]
    every = jobs(workflow, last)
    found = faults(workflow, every, json.loads(os.environ["NEEDS"]))
    for line in found:
        print(f"::error::{line}")
    if found:
        sys.exit(1)
    print("passed:", ", ".join(every))
