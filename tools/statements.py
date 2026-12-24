"""Locks what the Rattle proofs promise.

    python tools/statements.py check     # fails if a crate's statement differs from statements/CRATE.txt
    python tools/statements.py update    # rewrites statements/

Every crate of rattle/ is recorded. The record of a library (a crate with a lib.rt) has the public items of all its
source files: functions and methods by their headers (signature and contract), and types, constants, traits and
impls. That of a program without a library has the headers in the modules that `main.rt` calls. Both have the types
and models these name, every file of specs/ and lemmas/ (and of dependency crates), the files that give trait
members, the Bazel file and the Rattle commit. Comments and layout are dropped, so only tokens count. An item of a
form that this file does not know, such as a macro, is recorded whole.

Not covered: what main.rt does around the call (which arguments it passes, what it prints), function bodies and
private contracts (the proofs cover those), Rattle and AnTT beyond the pinned commit, and the specs/*.md text.
"""
import difflib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The words that start a clause: each may have a `*` and a name before its `{` (`clause` in Rattle's
# compiler/syntax/src/parser/signatures.rt). The other two clauses are `ghost NAME: {` and `for "NAME" {`.
CLAUSES = ("requires", "ensures", "always", "canceled", "panics_only_if", "spec", "total_if")
ITEMS = ("use", "ghost", "mod", "const", "static", "type", "fn", "struct", "enum", "trait", "impl")
# A comment of a Bazel file, or a string, whose text is group 2.
BAZEL = re.compile(r"""#[^\n]*|(\"{3}|'{3}|["'])((?:\\.|(?!\1).)*)\1""", re.S)

# A lone quoted name, a string or a bracket, else a word. A `{` before `-` opens a comment, not a bracket.
ANTT = re.compile(r'\s+|(?P<line>--[^\n]*)|(?P<block>\{-)|"(?:\\.|[^"\\])*"|[()\[\]{}⦃⦄,;]|[^\s()\[\]{}⦃⦄,;"]+')
RUST = re.compile(r"""\s+|(?P<line>//[^\n]*)|(?P<block>/\*)|[bc]?r(?P<raw>\#*)"(?s:.*?)"(?P=raw)|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])'|'\w+|\w+"""
                  r"""|::|->|=>|==|!=|<=|>=|&&|\|\||\.\.=|\.\.|\S""")
RUST_OPENS, RUST_CLOSES = ("::", ".", "#", "!", "&", "<"), ("::", ".", ":", "<", ">", "!", "(")
OPEN, CLOSE = ("(", "[", "{", "⦃"), (")", "]", "}", "⦄")
# A clause's word after one of these is a Rust name, as in `if always {`. A `!` after `->` is a return type.
NO_CLAUSE_AFTER = ("if", "while", "match", "in", "return", "mut", "=", "==", "!=", "<=", ">=", "&&", "||", "!", "&",
                   "*", "+", "-", "/", "%", "^", "|", "<", ".", "..", "..=", "=>")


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


def angled(tokens):
    """Whether these tokens end inside the `<` of generic arguments."""
    brackets = angles = 0
    for i in range(len(tokens) - 1, -1, -1):
        token = tokens[i]
        if isinstance(token, Block):
            continue
        if token in CLOSE:
            brackets += 1
        elif token in OPEN:
            if not brackets:
                return False
            brackets -= 1
        elif not brackets:
            # `&&` after an operand is an operator, and elsewhere two references of a type.
            if token in (";", "||", "if", "while", "match", "return") or (
                    token == "&&" and i and re.fullmatch(r"\w+|[)\]]", tokens[i - 1])):
                return False
            if token == "<" and not angles:
                return True
            angles += (token == ">") - (token == "<")
    return False


def clause_word(tokens, at):
    """Whether the clause's word at tokens[at] can start a clause, and is not a Rust name."""
    before = tokens[at - 1] if at else ""
    if isinstance(before, Block):
        return True
    if before == ">":  # The end of a type, or a comparison.
        return angled(tokens[:at - 1])
    return before not in NO_CLAUSE_AFTER or tokens[max(at - 2, 0):at] == ["->", "!"]


def opens_antt(tokens):
    """Whether a `{` after these tokens starts a clause, a ghost item or a `prove!`, and not Rust."""
    last = tokens[::-1][:3] + [""] * 3
    # A block is never a word, whatever it says, as in `ensures { spec } {`.
    word = ["" if isinstance(token, Block) else token for token in last]

    def clause(back, words=CLAUSES):
        return word[back] in words and clause_word(tokens, len(tokens) - 1 - back)

    name = re.fullmatch(r"\w+|\*", word[0])
    return (clause(0, (*CLAUSES, "ghost"))
            or bool(name) and clause(1)
            or bool(name) and word[1] == "*" and clause(2)
            or word[2] == "ghost" and word[0] in (":", "=")
            or word[0] == "=" and isinstance(last[1], Block)
            or word[1] == "for" and word[0].startswith('"')
            or word[:2] == ["!", "prove"])


def braced(text, at, pattern):
    """The tokens up to the `}` that closes a `{` which ends at `at`, and the end of that `}`."""
    depth, inner = 1, []
    for token, end in lex(text, pattern, at):
        depth += (token == "{") - (token == "}")
        if not depth:
            return inner, end
        inner.append(token)
    raise ValueError("unterminated braces")


def rust_tokens(text):
    """A .rt file's tokens. A clause's `{ ... }` is one Block, and a const generic's is one token."""
    tokens, at = [], 0
    while True:
        for token, end in lex(text, RUST, at):
            if token == "{" and opens_antt(tokens):
                inner, at = braced(text, end, ANTT)
                tokens.append(Block(render(inner)))
                break
            if token == "{" and tokens and (tokens[-1] == "<" or tokens[-1] in (",", "=") and angled(tokens)):
                inner, at = braced(text, end, RUST)
                tokens.append(" ".join(["{", *inner, "}"]))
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


def keyword(item):
    """The place of the word that says what an item is, or None. In `const fn` that is `fn`."""
    depth = 0
    for i, token in enumerate(item):
        depth += (token in OPEN) - (token in CLOSE)
        if not depth and token in ITEMS and not (
                token == "const" and item[i + 1:i + 2] in (["fn"], ["async"], ["unsafe"], ["extern"])):
            return i
    return None


def items(tokens):
    """Splits a .rt file, or the inside of an impl, into its items."""
    item, depth, attribute = [], 0, False
    for token in tokens:
        item.append(token)
        if not depth and token == "[" and item[-2:-1] in (["#"], ["!"]):
            attribute = item[-2] == "!"
        depth += (token in OPEN) - (token in CLOSE)
        if depth or token not in (";", "}", "]"):
            continue
        word = keyword(item)
        braced = word is None or item[word] not in ("use", "const", "static", "type")
        if token == ";" or token == "}" and braced or token == "]" and attribute:
            yield item
            item, attribute = [], False
    if item:
        raise ValueError(f"unfinished item: {' '.join(item[:8])}")


def body(item, start):
    """The place of the first `{` from `start` that is in no bracket, which opens a body, or None."""
    depth = 0
    for i in range(start, len(item)):
        if item[i] == "{" and not depth:
            return i
        depth += (item[i] in OPEN) - (item[i] in CLOSE)
    return None


def kind(item):
    """(keyword, name, is public) of an item, looking past its attributes. A symbol for C is public."""
    i = keyword(item)
    if i is None:
        return ("inner" if item[:2] == ["#", "!"] else "other"), "", False
    public = not {"pub", "no_mangle", "export_name"}.isdisjoint(item[:i])
    if item[i] == "impl":
        head = item[i + 1:body(item, i)]
        return "impl", head[head.index("for") + 1 if "for" in head else 0], public
    return item[i], item[i + 1 + (item[i + 1] == "mut")], public


def header(item):
    """A function's attributes, signature and clauses, without its body."""
    return item[:body(item, 0)]


def show(item):
    """One item, with a line for each attribute and clause."""
    lines, part = [], []
    for token in item:
        if token in ("requires", "ensures", "total_if", "panics_only_if", "spec", "where") and part:
            lines.append(part)
            part = []
        part.append(token)
    return "\n".join(render(part, "" if i == 0 else "  ", rust=True) for i, part in enumerate(lines + [part]))


def promise(item):
    """What an item promises: a function without its body, an impl with its functions so, and any other item whole."""
    what = kind(item)[0]
    if what == "fn":
        return show(header(item))
    start = body(item, keyword(item)) if what == "impl" else 0
    members = list(items(item[start + 1:-1])) if what == "impl" else []
    if not any(kind(member)[0] == "fn" for member in members):
        return show(item)
    # The functions of a trait's impl have no `pub`, and can all be called.
    shown = [promise(m) for m in members if kind(m)[0] != "fn" or kind(m)[2] or "for" in item[:start]]
    return "\n".join([show(item[:start + 1]), *("  " + line for text in shown for line in text.splitlines()), "}"])


def crates(root):
    return sorted(p.parent.name for p in root.glob("rattle/*/BUILD.bazel"))


def with_dependencies(root, crate):
    """The crate and those below it: each crate of rattle/ that a string in its Bazel file names, whatever the form."""
    found = [crate]
    for name in found:
        for string in BAZEL.finditer((root / "rattle" / name / "BUILD.bazel").read_text()):
            label = re.match(r"(?:@@?)?//(\w+)(?:[:/]|$)", string.group(2) or "")
            if label and label.group(1) not in found and (root / "rattle" / label.group(1) / "BUILD.bazel").is_file():
                found.append(label.group(1))
    return found


def statement(root, crate):
    rattle = root / "rattle"
    pin = re.search(r"RATTLE_COMMIT: *(\w+)", (root / ".github/workflows/rattle.yml").read_text()).group(1)
    modules = {p: list(items(rust_tokens(p.read_text())))
               for name in with_dependencies(root, crate) for p in sorted(rattle.glob(f"{name}/src/**/*.rt"))}

    unread = [p.name for p in rattle.glob(f"{crate}/src/**/*") if p.is_file() and p.suffix != ".rt"]
    if unread:
        raise ValueError(f"{crate}: only .rt sources can be recorded, not {unread}")

    main, library = rattle / crate / "src/main.rt", rattle / crate / "src/lib.rt"
    roots = [path for path in (library, main) if path in modules]
    if not roots:
        raise ValueError(f"{crate}: neither src/lib.rt nor src/main.rt")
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
        entries = [rattle / crate / "src" / f"{module}.rt" for module in sorted({module for module, _ in calls})]
        if not entries:
            raise ValueError(f"{crate}: main.rt names no module of the crate")
        chosen[main] += [show(header(i)) for i in modules[main] if kind(i)[:2] == ("fn", "main")]
        chosen[main].append("calls " + ", ".join(sorted(f"{m}::{n}" for m, n in calls)))
    else:
        calls = set()
    if library in modules:
        entries = [path for path in modules if path.is_relative_to(rattle / crate) and path != main]

    for path in entries:
        parts = chosen.setdefault(path, [])
        parts += [promise(i) for i in modules[path] if kind(i)[0] == "fn" and kind(i)[2]]
        parts += [show(i) for i in modules[path] if kind(i)[0] == "mod" and path not in roots]
        known = {kind(i)[1] for i in modules[path] if kind(i)[0] != "fn" or kind(i)[2]}
        missing = sorted(n for m, n in calls if m == path.stem and n not in known)
        if missing:
            raise ValueError(f"{crate}: main.rt calls {path.stem}::{missing}, which is no public item there")

    specs = {p: antt(p.read_text()) for name in with_dependencies(root, crate)
             for pattern in ("specs/**/*.antt", "lemmas/**/*.antt", "proofs/Impls.antt", "proofs/Impls/**/*.antt")
             for p in sorted(rattle.glob(f"{name}/{pattern}"))}

    # The other items that these files offer, the types and constants that the headers name or the specs import, and
    # those that these name in turn.
    taken = {(path, n): item for path in entries for n, item in enumerate(modules[path])
             if kind(item)[0] in ("impl", "other") or library in modules and kind(item)[2]
             and kind(item)[0] in ("struct", "enum", "const", "static", "type", "trait")}
    imported = [i for found in specs.values() for i in found if re.search(r"\btypes\b", i)]
    names = set(re.findall(r"[^\W\d]\w*", "\n".join(imported + sum(chosen.values(), [])
                                                    + [promise(i) for i in taken.values()])))
    while True:
        more = {(path, n): item for path, found in modules.items() for n, item in enumerate(found)
                if (path, n) not in taken and kind(item)[1] in names
                and (kind(item)[0] in ("struct", "enum", "const", "static", "type", "trait")
                     or kind(item)[0] == "impl" and {"Model", "Owns"} & set(item[:body(item, 0)]))}
        if not more:
            break
        taken |= more
        names |= set(re.findall(r"[^\W\d]\w*", "\n".join(promise(i) for i in more.values())))
    for (path, _), item in sorted(taken.items()):
        chosen.setdefault(path, []).append(promise(item))

    # The imports, ghost ones included, say what the names in a chosen file mean.
    for path, parts in chosen.items():
        parts[:0] = [show(i) for i in modules[path] if kind(i)[0] in ("use", "ghost")
                     or path not in roots and kind(i)[0] == "inner"]

    build = BAZEL.sub(lambda m: "" if m.group(2) is None else m.group(), (rattle / crate / "BUILD.bazel").read_text())
    build = "\n".join(line.strip() for line in build.splitlines() if line.strip())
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
