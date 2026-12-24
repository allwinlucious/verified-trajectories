"""Every loop and every recursive function of the proved crates, read from the sources.

    docker compose run --rm py python tests/loops.py

A loop is a `while`, `loop` or `for` statement; a recursive function is one whose body calls its own name.
Each is named by its crate, its file and its function. `main.rt` (no contract) and the pattern package
`determinism_and_steps` (not shipped) are left out. tests/test_loop_inventory.py compares this list with the
table of docs/determinism-and-running-time.md, so a loop that is added, moved or removed has to be entered there.
"""
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEFT_OUT = {"determinism_and_steps"}
LOOP = re.compile(r"^\s*(?:'\w+:\s*)?(while|loop|for)\b")
FUNCTION = re.compile(r"^\s*(?:pub(?:\([a-z]+\))? )?(?:const )?(?:unsafe )?(?:extern \"C\" )?fn (\w+)")


def functions(text):
    """(name, first line, body) of each function: the body is from its opening brace to the matching one."""
    lines = re.sub(r"//[^\n]*", "", text).split("\n")
    out = []
    i = 0
    while i < len(lines):
        match = FUNCTION.match(lines[i])
        if not match:
            i += 1
            continue
        # Contract clauses come between the header and the body, each in braces of its own, which may
        # close on a later line. The body is the first brace outside them.
        depth, inside, j, first = 0, 0, i, None
        while j < len(lines):
            line = lines[j]
            if first is None and (inside or re.match(r"^\s*(requires|ensures|ghost)\b", line)):
                inside += line.count("{") - line.count("}")
            else:
                if first is None and "{" in line:
                    first = j
                depth += line.count("{") - line.count("}")
                if first is not None and depth == 0:
                    break
                if first is None and line.rstrip().endswith(";"):
                    break  # a declaration without a body
            j += 1
        if first is not None:
            out.append((match.group(1), i + 1, lines[first:j + 1]))
        i = j + 1 if first is not None else i + 1
    return out


def found(root=ROOT):
    """Counter of (crate, file, function, "loop" or "recursion")."""
    rows = Counter()
    for path in sorted((root / "rattle").glob("*/src/**/*.rt")):
        crate = path.relative_to(root / "rattle").parts[0]
        if path.name == "main.rt" or crate in LEFT_OUT:
            continue
        file = str(path.relative_to(root / "rattle" / crate))
        for name, _, body in functions(path.read_text()):
            for line in body:
                if LOOP.match(line):
                    rows[(crate, file, name, "loop")] += 1
            if any(re.search(rf"(?<![\w.:]){name}\(", line) for line in body[1:]):
                rows[(crate, file, name, "recursion")] += 1
    return rows


def main():
    rows = found()
    for (crate, file, name, kind), n in sorted(rows.items()):
        print(f"{crate:24s} {file:22s} {name:16s} {kind:10s} {n}")
    kinds = Counter()
    for (_, _, _, kind), n in rows.items():
        kinds[kind] += n
    print(f"{kinds['loop']} loops, {kinds['recursion']} recursive functions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
