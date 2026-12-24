"""Locks what the Rattle proofs promise.

    python tools/statements.py check     # fails if a crate's statement differs from statements/CRATE.txt
    python tools/statements.py update    # rewrites statements/

A crate is recorded if it builds a program, or is a published library (LIBRARIES). A program's record has the
headers (signature and contract) of the public functions in the modules that `main.rt` calls, a library's those
of every public function. Both have the types and models these name, every file of specs/ and lemmas/ (and of dependency crates), the files that
give trait members, the Bazel file and the Rattle commit. Comments and layout are dropped, so only tokens count.

Not covered: what main.rt does around the call (which arguments it passes, what it prints), function bodies and
internal contracts (the proofs cover those), Rattle and AnTT beyond the pinned commit, and the specs/*.md text.
"""
import difflib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Libraries that users call. They have no main.rt: every public module of lib.rt is recorded.
LIBRARIES = ("controller", "ffi", "motion")

# A lone quoted name, a string or a bracket, else a word. A `{` before `-` opens a comment, not a bracket.
ANTT = re.compile(r'\s+|(?P<line>--[^\n]*)|(?P<block>\{-)|"(?:\\.|[^"\\])*"|[()\[\]{}⦃⦄,;]|[^\s()\[\]{}⦃⦄,;"]+')
RUST = re.compile(r"""\s+|(?P<line>//[^\n]*)|(?P<block>/\*)|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])'|'\w+|\w+"""
                  r"""|::|->|=>|==|!=|<=|>=|&&|\|\||\.\.=|\.\.|\S""")
RUST_OPENS, RUST_CLOSES = ("::", ".", "#", "!", "&", "<"), ("::", ".", ":", "<", ">", "!", "(")
OPEN, CLOSE = ("(", "[", "{", "⦃"), (")", "]", "}", "⦄")


class Block(str):
    """A `{ ... }` of AnTT inside a .rt file, as one token."""


def skip_comment(text, at, opener, closer):
    depth = 0
    for mark in re.compile(f"{re.escape(opener)}|{re.escape(closer)}").finditer(text, at):
        depth += 1 if mark.group() == opener else -1
        if not depth:
            return mark.end()
    raise ValueError("unterminated block comment")


def lex(text, pattern, at=0):
    """Yields (token, its end), skipping whitespace and comments."""
    while at < len(text):
        match = pattern.match(text, at)
        if not match:
            raise ValueError(f"cannot read: {text[at:at + 40]!r}")
        if match.lastgroup == "block":
            at = skip_comment(text, at, *(("{-", "-}") if pattern is ANTT else ("/*", "*/")))
            continue
        at = match.end()
        if match.lastgroup != "line" and not match.group().isspace():
            yield match.group(), at


def opens_antt(before):
    """Whether a `{` after these tokens starts a clause, a ghost item or a `prove!`, and not Rust."""
    last = before[::-1][:3] + [""] * 3
    clauses = ("requires", "ensures")
    return (last[0] in (*clauses, "total_if", "panics_only_if", "spec", "ghost", "invariant", "decreases")
            or (last[1] in clauses or last[1] == "always") and re.fullmatch(r"\w+|\*", last[0]) is not None
            or last[2] in clauses and last[1] == "*"
            or last[2] == "ghost" and last[0] in (":", "=")
            or last[:2] == ["!", "prove"])


def rust_tokens(text):
    tokens, at = [], 0
    while True:
        for token, end in lex(text, RUST, at):
            if token == "{" and opens_antt(tokens):
                depth, inner = 1, []
                for word, at in lex(text, ANTT, end):
                    depth += (word == "{") - (word == "}")
                    if not depth:
                        break
                    inner.append(word)
                if depth:
                    raise ValueError("unterminated clause")
                tokens.append(Block(render(inner)))
                break
            tokens.append(token)
        else:
            return tokens


def render(tokens, indent="", rust=False):
    """Lays tokens out from the tokens alone, one conjunct or definition body a line."""
    lines, line, glue = [], "", True
    for token in tokens:
        if isinstance(token, Block):
            token = "{ " + token.strip() + " }"
            glue = False
        breaks = token in ("×", "⊎", "|") or len(line) + len(token) > 110
        if line and breaks:
            lines.append(line)
            line, glue = "  ", True
        closes = token in CLOSE[:2] + CLOSE[3:] or token in (",", ";") or rust and token in RUST_CLOSES
        line += token if glue or closes else " " + token
        glue = token in OPEN[:2] + OPEN[3:] or rust and token in RUST_OPENS
        if token in ("=", "in"):
            lines.append(line)
            line, glue = "  ", True
    lines.append(line)
    return "\n".join(indent + l.rstrip() for l in lines if l.strip())


def antt(text):
    """A file's top-level items, each of which begins in the first column."""
    words, items, at = [], [], 0
    for word, end in lex(text, ANTT):
        start = end - len(word)
        if words and (start == 0 or text[start - 1] == "\n"):
            items.append(words)
            words = []
        words.append(word)
    return [render(item) for item in items + [words] if item]


def items(tokens):
    """Splits a .rt file into top-level items."""
    item, depth, attribute = [], 0, False
    for token in tokens:
        item.append(token)
        if not depth and token == "[" and item[-2:-1] in (["#"], ["!"]):
            attribute = item[-2] == "!"
        depth += (token in OPEN) - (token in CLOSE)
        words = [t for t in item if t in ("use", "const", "static", "type", "fn", "struct", "enum", "impl", "mod")]
        braced = words[:1] not in (["use"], ["const"], ["static"], ["type"])
        if not depth and (token == ";" or token == "}" and braced or token == "]" and attribute):
            yield item
            item, attribute = [], False
    if item:
        raise ValueError(f"unfinished item: {' '.join(item[:8])}")


def kind(item):
    """(keyword, name, is public) of an item, looking past its attributes."""
    depth = 0
    for i, token in enumerate(item):
        depth += (token in OPEN) - (token in CLOSE)
        if not depth and token in ("use", "ghost", "mod", "const", "static", "type", "fn", "struct", "enum",
                                   "trait", "impl"):
            public = "pub" in item[:i]
            if token == "impl":
                head = item[i + 1:item.index("{", i)]
                return "impl", head[head.index("for") + 1 if "for" in head else 0], public
            return token, item[i + 1], public
    return ("inner" if item[:2] == ["#", "!"] else "other"), "", False


def header(item):
    """A function's attributes, signature and clauses, without its body."""
    depth = 0
    for i, token in enumerate(item):
        if token == "{" and not depth:
            return item[:i]
        depth += (token in OPEN) - (token in CLOSE)
    return item


def show(item):
    """One item, with a line for each attribute and clause."""
    lines, part = [], []
    for token in item:
        if token in ("requires", "ensures", "total_if", "panics_only_if", "spec", "where") and part:
            lines.append(part)
            part = []
        part.append(token)
    return "\n".join(render(part, "" if i == 0 else "  ", rust=True) for i, part in enumerate(lines + [part]))


def crates(root):
    return sorted(p.parent.name for p in root.glob("rattle/*/BUILD.bazel")
                  if "rattle_binary(" in p.read_text() or p.parent.name in LIBRARIES)


def with_dependencies(root, crate):
    found = [crate]
    for name in found:
        build = re.sub(r"#.*", "", (root / "rattle" / name / "BUILD.bazel").read_text())
        deps = " ".join(re.findall(r"\bdeps *= *\[([^\]]*)\]", build))
        found += [d for d in re.findall(r'"//(\w+)(?::\w+)?"', deps) if d not in found]
    return found


def statement(root, crate):
    rattle = root / "rattle"
    pin = re.search(r"RATTLE_COMMIT: *(\w+)", (root / ".github/workflows/rattle.yml").read_text()).group(1)
    modules = {p: list(items(rust_tokens(p.read_text())))
               for name in with_dependencies(root, crate) for p in sorted(rattle.glob(f"{name}/src/**/*.rt"))}

    main, library = rattle / crate / "src/main.rt", rattle / crate / "src/lib.rt"
    roots = [path for path in (library, main) if path in modules]
    local = [kind(i)[1] for path in roots for i in modules[path] if kind(i)[0] == "mod"]
    chosen = {path: [show(i) for i in modules[path] if kind(i)[0] in ("inner", "mod")] for path in roots}

    if main in modules:
        # main.rt: its theorem, and the names it takes from the crate's other modules, which are
        # its own or those of the crate's library.
        text = " ".join(t for i in modules[main] for t in i if not isinstance(t, Block))
        text = re.sub(rf"\b{crate} :: ", "", text)
        calls = set()
        for module, group, name in re.findall(r"\b(\w+) :: (?:\{ ([\w , ]+?) \}|(\w+))", text):
            if module in local:
                calls |= {(module, n) for n in re.findall(r"\w+", group or name)}
        entries = sorted({module for module, _ in calls})
        if not entries:
            raise ValueError(f"{crate}: main.rt names no module of the crate")
        chosen[main] += [show(header(i)) for i in modules[main] if kind(i)[:2] == ("fn", "main")]
        chosen[main].append("calls " + ", ".join(sorted(f"{m}::{n}" for m, n in calls)))
    else:
        calls, entries = set(), sorted(local)
        chosen[library] += [show(header(i)) for i in modules[library] if kind(i)[0] == "fn" and kind(i)[2]]

    for module in entries:
        path = rattle / crate / "src" / f"{module}.rt"
        chosen[path] = [show(header(i)) for i in modules[path] if kind(i)[0] == "fn" and kind(i)[2]]
        known = {kind(i)[1] for i in modules[path] if kind(i)[0] != "fn" or kind(i)[2]}
        missing = sorted(n for m, n in calls if m == module and n not in known)
        if missing:
            raise ValueError(f"{crate}: main.rt calls {module}::{missing}, which is no public item there")

    specs = {p: antt(p.read_text()) for name in with_dependencies(root, crate)
             for pattern in ("specs/**/*.antt", "lemmas/**/*.antt", "proofs/Impls.antt", "proofs/Impls/**/*.antt")
             for p in sorted(rattle.glob(f"{name}/{pattern}"))}

    # The types and constants that the headers name or the specs import, and those that these name in turn.
    imported = [i for found in specs.values() for i in found if re.search(r"\btypes\b", i)]
    names = set(re.findall(r"[^\W\d]\w*", "\n".join(imported + sum(chosen.values(), []))))
    taken = {}
    while True:
        more = {(path, n): item for path, found in modules.items() for n, item in enumerate(found)
                if (path, n) not in taken and kind(item)[1] in names
                and (kind(item)[0] in ("struct", "enum", "const", "static", "type", "trait")
                     or kind(item)[0] == "impl" and {"Model", "Owns"} & set(item[:item.index("{")]))}
        if not more:
            break
        taken |= more
        names |= set(re.findall(r"[^\W\d]\w*", "\n".join(show(i) for i in more.values())))
    for (path, _), item in sorted(taken.items()):
        chosen.setdefault(path, []).append(show(item))

    # The imports, ghost ones included, say what the names in a chosen file mean.
    for path, parts in chosen.items():
        parts[:0] = [show(i) for i in modules[path] if kind(i)[0] in ("use", "ghost")
                     or path not in roots and kind(i)[0] == "inner"]

    build = "\n".join(line for line in (re.sub(r"\s*#.*", "", l).strip() for l in
                      (rattle / crate / "BUILD.bazel").read_text().splitlines()) if line)
    sections = [("Rattle", pin), ("rattle/%s/BUILD.bazel" % crate, build)]
    sections += [(p.relative_to(root).as_posix(), "\n".join(parts)) for p, parts in sorted(chosen.items())]
    sections += [(p.relative_to(root).as_posix(), "\n".join(found)) for p, found in sorted(specs.items())]
    return "".join(f"== {title}\n{body}\n\n" for title, body in sections)


def differences(root):
    """A unified diff for each record that is missing, stale or has no crate."""
    wanted = {f"{c}.txt": statement(root, c) for c in crates(root)}
    held = {p.name: p.read_text() for p in (root / "statements").glob("*.txt")}
    return ["".join(difflib.unified_diff(held.get(n, "").splitlines(True), wanted.get(n, "").splitlines(True),
                                         f"statements/{n} (recorded)", f"statements/{n} (now)"))
            for n in sorted(wanted.keys() | held.keys()) if held.get(n) != wanted.get(n)]


def main(command, root=ROOT):
    if command == "update":
        (root / "statements").mkdir(exist_ok=True)
        for old in (root / "statements").glob("*.txt"):
            old.unlink()
        for crate in crates(root):
            (root / "statements" / f"{crate}.txt").write_text(statement(root, crate))
        return 0
    if command != "check":
        sys.exit(__doc__)
    changed = differences(root)
    if changed:
        print("".join(changed))
        print(f"{len(changed)} published statements differ from statements/. If that is meant, give the reason in "
              "spec/ and run:\n  docker compose run --rm py python tools/statements.py update")
        return 1
    print(f"The published statements of {len(crates(root))} crates match statements/.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) == 2 else ""))
