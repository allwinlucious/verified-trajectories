"""The loops and recursive functions of the proved crates, read from the sources.

    docker compose run --rm py python tests/loops.py            # the list
    docker compose run --rm py python tests/loops.py compare    # fails when the table in the docs differs

`compare` prints what the sources have that the table of docs/determinism-and-running-time.md lacks, and the
reverse, and fails if there is any. A `for` over a range that is written as a number has to have that number in the
column *Believed*. The other bounds are read by a person: a change that adds a loop also adds its row.

What is found, by text:
- a loop: `while`, `loop` or `for … in`, as a statement or inside an expression;
- a recursion: a function whose body calls its own name (`f(`, `f::<…>(`, `Self::f(`, `self.f(`), or calls
  functions of its file that lead back to it;
- a library call that loops over its argument: the names in LIBRARY.

What is not found: recursion through a function of another file, a loop inside any other library function (a
`push` that has to move its vector, the allocator), and anything in `main.rt`, which has no contract. Two
functions of one file with the same name (in two `impl` blocks) are read as one. The pattern package
`determinism_and_steps` is left out because nothing of it is shipped.
"""
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "determinism-and-running-time.md"
HEADING = "## Every loop and recursion"
LEFT_OUT = {"determinism_and_steps"}
KINDS = ("loop", "recursion", "library")
LOOP = re.compile(r"(?<![\w.'])(?:while\b|loop\s*\{|for\s+[^;{]*?\sin\s)")
LIBRARY = re.compile(r"\.(extend_from_slice|copy_from_slice|to_vec|resize|fill)\(")
FUNCTION = re.compile(r"^\s*(?:pub(?:\([a-z]+\))? )?(?:const )?(?:unsafe )?(?:extern \"C\" )?fn (\w+)")
RANGE = re.compile(r"\bfor\s+\w+\s+in\s+0\.\.(\w+)")
CONSTANT = re.compile(r"\bconst (\w+): \w+ = (\d+);")
CLAUSE = re.compile(r"^\s*(requires|ensures|ghost|where)\b")


def functions(text):
    """(name, body lines) of each function: the body is from its opening brace to the matching one."""
    # In a contract `//` also makes a fraction, as in `1 // 2 }`, so there only a whole line can be a comment.
    raw = re.sub(r"(?m)^\s*//[^\n]*", "", text)
    raw = re.sub(r'"((?:[^"\\\n]|\\.)*)"', lambda text: text[0] if text[1] == "C" else '""', raw).split("\n")  # "for" in a text is no loop
    lines = [re.sub(r"//.*", "", line) for line in raw]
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
            if first is None and (inside or CLAUSE.match(line)):
                line = raw[j]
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
            out.append((match.group(1), lines[first:j + 1]))
        i = j + 1 if first is not None else i + 1
    return out


def calls(name):
    """Matches a call of the function `name` of the same file, not a method or a function of another module."""
    return re.compile(rf"(?:(?<![\w.:])|(?<=Self::)|(?<=self\.)){name}(?:::<[^>]*>)?\(")


def recursive(bodies):
    """The names of the functions that can reach themselves through calls inside the file."""
    reach = {name: {other for other in bodies if calls(other).search(text)} for name, text in bodies.items()}
    out = set()
    for name in bodies:
        seen, todo = set(), list(reach[name])
        while todo:
            other = todo.pop()
            if other not in seen:
                seen.add(other)
                todo.extend(reach[other])
        if name in seen:
            out.add(name)
    return out


def found(root=ROOT):
    """Counter of (crate, file, function, kind)."""
    rows = Counter()
    for path in sorted((root / "rattle").glob("*/src/**/*.rt")):
        crate = path.relative_to(root / "rattle").parts[0]
        if path.name == "main.rt" or crate in LEFT_OUT:
            continue
        file = str(path.relative_to(root / "rattle" / crate))
        bodies = {}
        for name, body in functions(path.read_text()):
            text = "\n".join(body)
            for kind, count in (("loop", len(LOOP.findall(text))), ("library", len(LIBRARY.findall(text)))):
                if count:
                    rows[(crate, file, name, kind)] += count
            # Without the first line, which may still hold the end of the function's own header.
            bodies[name] = bodies.get(name, "") + "\n" + "\n".join(body[1:])
        for name in recursive(bodies):
            rows[(crate, file, name, "recursion")] += 1
    return rows


def ranges(root=ROOT):
    """(crate, file, function, "loop") to the lengths of its `for` loops over a range that is written as a number."""
    out = {}
    for path in sorted((root / "rattle").glob("*/src/**/*.rt")):
        crate = path.relative_to(root / "rattle").parts[0]
        if path.name == "main.rt" or crate in LEFT_OUT:
            continue
        text = path.read_text()
        constants = dict(CONSTANT.findall(text))
        for name, body in functions(text):
            ends = [constants.get(end, end) for end in RANGE.findall("\n".join(body))]
            if numbers := [end for end in ends if end.isdigit()]:
                key = (crate, str(path.relative_to(root / "rattle" / crate)), name, "loop")
                out[key] = out.get(key, []) + numbers
    return out


def cells(line):
    """The cells of one table row. A `\\|` inside a cell is a bar of the text, not the end of the cell."""
    line = line.strip()
    if not line.startswith("|"):
        return []
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line)[1:-1]]


def listed(text):
    """(Counter of (crate, file, function, kind), problems) of the table under HEADING."""
    if HEADING not in text:
        return Counter(), ["the page has no table of loops"]
    section = text.split(HEADING, 1)[1].split("\n## ", 1)[0]
    rows, problems = Counter(), []
    for line in section.split("\n"):
        row = cells(line)
        if len(row) < 5 or row[0] in ("Crate", "") or set(row[0]) <= set("-: "):
            continue
        crate, file, function, kind, count = row[0], row[1].strip("`"), row[2].strip("`"), row[3], row[4]
        key = (crate, file, function, kind)
        if kind not in KINDS or not count.isdigit() or int(count) < 1:
            problems.append(f"bad row: {' '.join(key)} {count}")
            continue
        if key in rows:
            problems.append(f"duplicate row: {' '.join(key)}")
        rows[key] += int(count)
        if len(row) < 8 or any(not cell for cell in row[5:8]):
            problems.append(f"row without bounds: {' '.join(key)}")
    if not rows:
        problems.append("the table of loops is empty")
    return rows, problems


def compare(in_sources, text):
    """Lines that say how the sources and the table differ; none when they agree."""
    rows, lines = listed(text)
    for key in sorted(set(in_sources) | set(rows)):
        have, said = in_sources[key], rows[key]
        if have and not said:
            lines.append(f"new in the sources: {' '.join(key)} ({have})")
        elif said and not have:
            lines.append(f"only in the table: {' '.join(key)} ({said})")
        elif have != said:
            lines.append(f"{' '.join(key)}: {have} in the sources, {said} in the table")
    return lines


def compare_ranges(in_sources, text):
    """Lines for the rows whose column *Believed* lacks the length of a loop. A row that is missing is left to `compare`."""
    believed = {}
    for line in text.split(HEADING, 1)[-1].split("\n## ", 1)[0].split("\n"):
        row = cells(line)
        if len(row) >= 7:
            believed[(row[0], row[1].strip("`"), row[2].strip("`"), row[3])] = row[6]
    return [f"{' '.join(key)}: {number} passes in the sources, but the table says: {believed[key]}"
            for key, numbers in sorted(in_sources.items()) if key in believed
            for number in numbers if not re.search(rf"(?<![\d.]){number}(?![\d.]*\d)", believed[key])]


def totals(rows):
    count = Counter()
    for (_, _, _, kind), n in rows.items():
        count[kind] += n
    return f"{count['loop']} loops, {count['recursion']} recursive functions, {count['library']} library calls that loop"


def main(arguments):
    rows = found()
    if arguments == ["compare"]:
        text = PAGE.read_text()
        lines = compare(rows, text) + compare_ranges(ranges(), text)
        for line in lines:
            print(line)
        print(f"{totals(rows)} in the sources; {len(lines)} differences from the table of docs/{PAGE.name}")
        return 1 if lines else 0
    if arguments:
        print(__doc__)
        return 2
    for (crate, file, name, kind), n in sorted(rows.items()):
        print(f"{crate:24s} {file:22s} {name:16s} {kind:10s} {n}")
    print(totals(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
