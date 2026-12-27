"""Locks what the Rattle proofs promise.

    python tools/statements.py check     # fails if a crate's statement differs from statements/CRATE.txt
    python tools/statements.py update    # rewrites statements/, which is also how a merge conflict there is solved

Each text is recorded once: statements/CRATE.txt has the crates that a crate of rattle/ depends on, its Bazel file and
what is taken from its own files, and rattle.txt the Rattle commit. From the .rt files of it and below it, a library
(with a lib.rt) takes its public items, functions by their headers (signature and contract), and a program without one
the headers in the modules that `main.rt` calls; both take the types and models these name. All of specs/ is recorded,
and lemmas/ where a contract imports from it (else it is proof). Comments and layout are dropped.

Not covered: what main.rt does around the call (which arguments it passes, what it prints), function bodies and private
contracts (the proofs cover those), Rattle and AnTT beyond the pinned commit, and the specs/*.md text. The lock guards
against accidental changes to a contract. It is not Rattle's parser, and no defence against deliberate obfuscation.

A .rt file is read by where the reader is. An item's header follows the grammar of Rattle's parser, which says where
clauses, ghost blocks and const generics can be. A function's body, an initializer or a macro is skipped as it stands,
matching brackets by Rust's rules as Rattle does, and no clause or const generic is looked for there; the one AnTT
read in it is `prove!`. What the tool cannot read for certain stops it with an error.
"""
import difflib
import itertools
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

# A lone quoted name, a string, a byte or a bracket, else a word. A `{` before `-` opens a comment, not a bracket.
ANTT = re.compile(r"""\s+|(?P<line>--[^\n]*)|(?P<block>\{-)|"(?:\\.|[^"\\\n])*"|«[^»\n]*»
                      |b'(?:[^'\\\n]|\\[\\"'nrt0])'(?=$|[\s(){}.;,@"«⦃⦄])
                      |[()\[\]{}⦃⦄,;]|[^\s()\[\]{}⦃⦄,;"«]+""", re.X)
RUST = re.compile(r"""
    \s+ | (?P<line>//[^\n]*) | (?P<block>/\*)
    # Strings, byte strings and C strings, raw or not. A backslash may stand before a line break.
    | [bc]?r(?P<raw>\#*)"(?s:.*?)"(?P=raw) | (?P<unended>[bc]?r\#*") | [bc]?"(?:\\[\s\S]|[^"\\])*"
    # A character or a byte, then a lifetime or a label.
    | b?'(?:\\(?:x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]+\}|[nrt0\\'"])|[^'\\\n\r\t])' | '\w+(?![\w'])
    | r\#\w+ | \w+ | :: | -> | => | == | != | <= | >= | && | \|\| | \.\.= | \.\.
    # The other printable ASCII, so no quote that nothing closed, and no backslash or backtick.
    | [!#-&(-\[\]-_{-~]""", re.X)
# For the end of a block of AnTT by Rust's rules, where any character may be.
ANY_RUST = re.compile(RUST.pattern + r"| \S", re.X)
RUST_OPENS, RUST_CLOSES = ("::", ".", "#", "!", "&", "<"), ("::", ".", ":", "<", ">", "!", "(")
OPEN, CLOSE = ("(", "[", "{", "⦃"), (")", "]", "}", "⦄")
# Reserved words that only ever start AnTT.
CONTRACT = ("requires", "ensures", "ghost")
# After one of these comes a type, even one with the name of a clause, as `precedes_type` of Rattle's item_text.rt.
TYPE_FOLLOWS = ("->", "::", "&", "&&", "mut", "const")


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
        if not match or match.lastgroup == "unended":
            raise ValueError(f"cannot read: {text[at:at + 40]!r}")
        if match.lastgroup == "block":
            at = skip_comment(text, at, *(("{-", "-}") if pattern is ANTT else ("/*", "*/")))
            continue
        at = match.end()
        if match.lastgroup != "line" and not match.group().isspace():
            yield match.group(), at


def braced(text, at, pattern):
    """The tokens up to the `}` that closes a `{` which ends at `at`, and the end of that `}`."""
    depth, inner = 1, []
    for token, end in lex(text, pattern, at):
        depth += (token == "{") - (token == "}")
        if not depth:
            return inner, end
        inner.append(token)
    raise ValueError("unterminated braces")


class Reader:
    """Reads a .rt file into tokens, by where it is: among items, in an item's header, or in what is skipped."""

    def __init__(self, text):
        self.text, self.at, self.tokens = text, 0, []

    def fail(self, why):
        raise ValueError(f"line {self.text.count(chr(10), 0, self.at) + 1}: {why}")

    def peek(self, skip=0):
        """The token that comes next, or after `skip` more, or "" at the end of the file."""
        return next(itertools.islice(lex(self.text, RUST, self.at), skip, None), ("", 0))[0]

    def take(self, wanted=None):
        """Keeps the next token, which has to match `wanted`."""
        token, end = next(lex(self.text, RUST, self.at), ("", len(self.text)))
        if not token or wanted and not re.fullmatch(wanted, token):
            self.fail(f"cannot read `{token or 'the end of the file'}` here")
        self.at = end
        self.tokens.append(token)
        return token

    def antt(self):
        """A `{ ... }` of AnTT, as one Block."""
        if self.peek() != "{":
            self.fail("expected the `{` of a block of AnTT")
        inner, self.at = braced(self.text, next(lex(self.text, RUST, self.at))[1], ANTT)
        self.tokens.append(Block(render(inner)))

    def prove(self):
        """The block of a `prove!`. Rattle finds the end of the body around it by Rust's rules, so they must agree."""
        rust_end = braced(self.text, next(lex(self.text, RUST, self.at))[1], ANY_RUST)[1]
        self.antt()
        if self.at != rust_end:
            self.fail("this prove! ends elsewhere when it is read as Rust, as for the end of its body")

    def group(self, fields=False):
        """A bracket and all up to the one that closes it, as it stands: no clause and no const generic is looked
        for. With `fields`, it is the body of a struct or an enum, which can have ghost fields."""
        wanted = [CLOSE[OPEN.index(self.take())]]
        while wanted:
            token = self.peek()
            if token == "{" and self.tokens[-2:] == ["prove", "!"]:
                self.prove()
            elif fields and token == "ghost":
                self.clause()
            elif token in CONTRACT or token == "for" and self.peek(1).startswith('"'):
                self.fail(f"a contract (`{token}`) in brackets or a body, which this tool does not read")
            else:
                self.take()
                if token in OPEN:
                    wanted.append(CLOSE[OPEN.index(token)])
                elif token in CLOSE and token != wanted.pop():
                    self.fail(f"`{token}` closes another kind of bracket")

    def at_clause(self):
        """In a signature, after the parameters. As `at_clause` of Rattle's parser/types.rt."""
        word = self.peek()
        if word in CONTRACT:
            return True
        if word == "for":
            return self.peek(1).startswith('"')
        if word not in CLAUSES or not re.fullmatch(r"\{|\*|\w+", self.peek(1)):
            return False
        before = next((t for t in reversed(self.tokens) if not re.fullmatch(r"'\w+", t)), "")
        return before not in TYPE_FOLLOWS

    def clause(self):
        """As `clause` of Rattle's parser/signatures.rt."""
        word = self.take()
        if word == "ghost":
            self.take(r"\w+")
            self.take(":")
        elif word == "for":
            self.take('".*"')
        else:
            if self.peek() == "*":
                self.take()
            if re.fullmatch(r"\w+", self.peek()):
                self.take()
        self.antt()

    def ghost(self):
        """`ghost { use .. };` or `ghost NAME: { type } = { value };`, as in Rattle's parser/items.rt."""
        self.take()
        if self.peek() == "{":
            self.antt()
        else:
            self.take(r"\w+")
            for mark in (":", "="):
                if self.peek() == mark:
                    self.take()
                    self.antt()
        self.take(";")

    def initializer(self):
        """The `= value;` of a const or a static, which is code as a body is."""
        while self.peek() != ";":
            if self.peek() in OPEN:
                self.group()
            elif self.peek() in CLOSE + CONTRACT:
                self.fail(f"cannot read `{self.peek()}` in a value")
            else:
                self.take()
        self.take()

    def item(self):
        """One item: its header by the grammar of items, and what it has after that."""
        start, angles, parameters, claused = len(self.tokens), 0, False, False
        while True:
            item = self.tokens[start:]
            place = keyword(item)
            word = None if place is None else item[place]
            if word == "fn" and parameters and not angles and self.at_clause():
                self.clause()
                claused = True
                continue
            token = self.peek()
            if claused and token not in ("{", ";"):
                self.fail(f"after a clause comes another or the body, not `{token}`")
            if token == ";":
                return self.take()
            if token == "ghost" and word is None:
                return self.ghost()
            if token in CONTRACT:
                self.fail(f"`{token}` outside the place for a contract")
            if token == "=" and word in ("const", "static") and not angles:
                return self.initializer()
            if token in ("(", "["):
                inner_attribute = token == "[" and item == ["#", "!"]
                self.group()
                if inner_attribute:
                    return
                parameters = parameters or word == "fn" and token == "(" and not angles
            elif token == "{" and angles:  # A const generic argument, which is one token.
                first = len(self.tokens)
                self.group()
                self.tokens[first:] = [" ".join(self.tokens[first:])]
            elif token == "{":
                if word == "fn":
                    return self.group()
                if word in ("struct", "enum"):
                    return self.group(fields=True)
                if word in ("impl", "trait", "mod") or word is None and "extern" in item[-2:]:
                    self.take()
                    return self.read_items(closing=True)
                if word is None and "!" in item[-2:]:  # A macro's call or definition.
                    return self.group()
                if word != "use":
                    self.fail("cannot tell what this `{` opens")
                self.group()
            else:
                # `>=` is a level's bound, as in `where l >= 1`, and elsewhere a `>` that would not be counted.
                if token in CLOSE or token in ("<=", ">=") and (angles or "where" not in item):
                    self.fail(f"cannot read `{token}` in the header of an item")
                angles += (token == "<") - (token == ">")
                if angles < 0:
                    self.fail("a `>` that closes nothing")
                self.take()

    def read_items(self, closing=False):
        """The items of the file, or of an `impl`, `trait`, `mod` or `extern` block up to its `}`."""
        while self.peek() != ("}" if closing else ""):
            self.item()
        if closing:
            self.take()


def rust_tokens(text):
    """A .rt file's tokens. A block of AnTT is one Block, and a const generic's `{ ... }` is one token."""
    reader = Reader(text)
    reader.read_items()
    return reader.tokens


def read(path):
    try:
        return list(items(rust_tokens(path.read_text())))
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from None


def render(tokens, indent="", rust=False):
    """Lays tokens out from the tokens alone, one conjunct or definition body a line."""
    lines, line, glue = [], "", True
    for token in tokens:
        if isinstance(token, Block):
            token = "{ " + token.strip() + " }"
            glue = False
        if line and (token in ("×", "⊎", "|") or len(line) + len(token) > 110):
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
        ends_at_brace = token == "}" and (word is None or item[word] not in ("use", "const", "static", "type"))
        if token == ";" or ends_at_brace or token == "]" and attribute:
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


def show(item):
    """One item, with a line for each attribute and clause."""
    parts = [[]]
    for token in item:
        if token in ("requires", "ensures", "total_if", "panics_only_if", "spec", "where") and parts[-1]:
            parts.append([])
        parts[-1].append(token)
    return "\n".join(render(part, "  " if i else "", rust=True) for i, part in enumerate(parts))


def promise(item):
    """What an item promises: a function without its body, an impl with its functions so, and any other item whole."""
    what = kind(item)[0]
    if what == "fn":
        return show(item[:body(item, 0)])
    start = body(item, keyword(item)) if what == "impl" else 0
    members = list(items(item[start + 1:-1])) if what == "impl" else []
    if not any(kind(member)[0] == "fn" for member in members):
        return show(item)
    # The functions of a trait's impl have no `pub`, and can all be called.
    shown = [promise(m) for m in members if kind(m)[0] != "fn" or kind(m)[2] or "for" in item[:start]]
    return "\n".join([show(item[:start + 1]), *("  " + line for text in shown for line in text.splitlines()), "}"])


def crates(root):
    return sorted(p.parent.name for p in root.glob("rattle/*/BUILD.bazel"))


def dependencies(root, crate):
    """The crates of rattle/ that a string in the crate's Bazel file names, whatever the form."""
    labels = (re.match(r"(?:@@?)?//(\w+)(?:[:/]|$)", string.group(2) or "")
              for string in BAZEL.finditer((root / "rattle" / crate / "BUILD.bazel").read_text()))
    return sorted({label.group(1) for label in labels if label and label.group(1) in crates(root)} - {crate})


def with_dependencies(root, crate):
    """The crate and those below it."""
    found = [crate]
    for name in found:
        found += [below for below in dependencies(root, name) if below not in found]
    return found


def statements(root):
    """The record of each crate and of the Rattle commit, as {name: text}."""
    rattle = root / "rattle"
    if "rattle" in crates(root):
        raise ValueError("rattle: a crate cannot have the name of the pinned commit's record")
    sources = {p: read(p) for c in crates(root) for p in sorted(rattle.glob(f"{c}/src/**/*.rt"))}
    specs = {p: antt(p.read_text()) for c in crates(root)
             for pattern in ("specs/**/*.antt", "lemmas/**/*.antt", "proofs/Impls.antt", "proofs/Impls/**/*.antt")
             for p in sorted(rattle.glob(f"{c}/{pattern}"))}

    # A crate takes `mine`, places of .rt items in it and below it. Each item is recorded once, with its file's crate.
    chosen, called, types = {}, {}, ("struct", "enum", "const", "static", "type", "trait")
    for crate in crates(root):
        closure = with_dependencies(root, crate)
        modules = {p: found for p, found in sources.items() if p.relative_to(root).parts[1] in closure}
        if unread := [p.name for p in rattle.glob(f"{crate}/src/**/*") if p.is_file() and p.suffix != ".rt"]:
            raise ValueError(f"{crate}: only .rt sources can be recorded, not {unread}")
        main, library = rattle / crate / "src/main.rt", rattle / crate / "src/lib.rt"
        roots = [path for path in (library, main) if path in modules]
        if not roots:
            raise ValueError(f"{crate}: neither src/lib.rt nor src/main.rt")
        local = [kind(i)[1] for path in roots for i in modules[path] if kind(i)[0] == "mod"]
        mine = {path: {n for n, i in enumerate(modules[path]) if kind(i)[0] in ("inner", "mod")} for path in roots}
        calls = set()
        if main in modules:
            # main.rt: its theorem, and the names it takes from the crate's other modules, its own or its library's.
            text = re.sub(rf"\b{crate} :: ", "", " ".join(t for i in modules[main] for t in i if not isinstance(t, Block)))
            found = re.findall(r"\b(\w+) :: (?:\{ ([\w , ]+?) \}|(\w+))", text)
            calls = {(module, n) for module, group, name in found if module in local
                     for n in re.findall(r"\w+", group or name)}
            entries = [rattle / crate / "src" / f"{module}.rt" for module in sorted({module for module, _ in calls})]
            if not entries:
                raise ValueError(f"{crate}: main.rt names no module of the crate")
            mine[main] |= {n for n, i in enumerate(modules[main]) if kind(i)[:2] == ("fn", "main")}
            called[main] = ["calls " + ", ".join(sorted(f"{m}::{n}" for m, n in calls))]
        if library in modules:
            entries = [path for path in modules if path.is_relative_to(rattle / crate) and path != main]
        public = ("fn", *types) if library in modules else ("fn",)  # Offered too: impls and modules.
        for path in entries:
            mine.setdefault(path, set()).update(n for n, i in enumerate(modules[path]) if kind(i)[0] in (
                "impl", "other", "mod") or kind(i)[0] in public and kind(i)[2])
            known = {kind(i)[1] for i in modules[path] if kind(i)[0] != "fn" or kind(i)[2]}
            if missing := sorted(n for m, n in calls if m == path.stem and n not in known):
                raise ValueError(f"{crate}: main.rt calls {path.stem}::{missing}, which is no public item there")
        # And the types and constants that these or the specs' imports name, and those that these name in turn.
        named = called.get(main, []) + [i for p, found in specs.items() if p.relative_to(root).parts[1] in closure
                                        for i in found if re.search(r"\btypes\b", i)]
        named += [promise(modules[path][n]) for path, places in mine.items() for n in places]
        names = set()
        while named:
            names |= set(re.findall(r"[^\W\d]\w*", "\n".join(named)))
            more = [(path, n, item) for path, found in modules.items() for n, item in enumerate(found)
                    if n not in mine.get(path, ()) and kind(item)[1] in names
                    and (kind(item)[0] in types
                         or kind(item)[0] == "impl" and {"Model", "Owns"} & set(item[:body(item, 0)]))]
            for path, n, _ in more:
                mine.setdefault(path, set()).add(n)
            named = [promise(item) for _, _, item in more]
        for path, places in mine.items():
            chosen.setdefault(path, set()).update(places)

    shown = {}
    for path, places in chosen.items():
        # The imports, ghost ones included, say what the names in a chosen file mean.
        places |= {n for n, i in enumerate(sources[path]) if kind(i)[0] in ("use", "ghost", "inner")}
        shown[path] = "\n".join([promise(sources[path][n]) for n in sorted(places)] + called.get(path, []))

    pin = re.search(r"RATTLE_COMMIT: *(\w+)", (root / ".github/workflows/rattle.yml").read_text()).group(1)
    records, libraries = {"rattle": [("Rattle", pin)]}, {name: set() for name in ("core", "alloc", "std")}
    for crate in crates(root):
        build = (rattle / crate / "BUILD.bazel").read_text()
        build = BAZEL.sub(lambda m: "" if m.group(2) is None else m.group(), build)
        for name in re.findall(r'\bname *= *"(\w+)"', build):
            libraries.setdefault(name, set()).add(crate)
        build = "\n".join(line.strip() for line in build.splitlines() if line.strip())
        records[crate] = [("depends on", " ".join(dependencies(root, crate))), (f"rattle/{crate}/BUILD.bazel", build)]
    # lemmas/ is contract where a spec or a recorded .rt text imports from it, directly or through such lemmas:
    # `Rattle.NAME.specs.Lemmas` is library NAME's (Rattle's own have no folder here), any other `Lemmas` the crate's or
    # one below it. specs/Lemmas may also import by short names: more than `mod` lines there count the crate's lemmas/.
    texts = {p: "\n".join(found) for p, found in specs.items()}
    lemmas = {p: texts.pop(p) for p in specs if p.relative_to(root).parts[2] == "lemmas"}
    contracts = [*shown.items(), *texts.items()]
    for path, text in contracts:  # Which grows as lemmas turn out to be contract.
        crate, *where = path.relative_to(rattle).with_suffix("").parts
        listing = where[:2] == ["specs", "Lemmas"] and any(not re.fullmatch(r"(pub )?mod \S+", i) for i in specs[path])
        below = {crate} if listing else set()
        for owner in re.findall(r"(?:\bRattle\.(\w+)\.specs\.)?\bLemmas\b", re.sub(r"\bmod Lemmas\b", "", text)):
            below |= libraries[owner] if owner in libraries else set(with_dependencies(root, crate))
        for lemma in [p for p in lemmas if p.relative_to(root).parts[1] in below]:
            contracts.append((lemma, lemmas[lemma]))
            texts[lemma] = lemmas.pop(lemma)

    for path, text in [*sorted(shown.items()), *sorted(texts.items())]:
        records[path.relative_to(root).parts[1]].append((path.relative_to(root).as_posix(), text))
    return {name: "".join(f"== {title}\n{body}\n\n" for title, body in found) for name, found in records.items()}


def main(command, root=ROOT):
    if command not in ("check", "update"):
        sys.exit(__doc__)
    wanted = statements(root)
    held = {p.stem: p.read_text() for p in (root / "statements").glob("*.txt")}
    if command == "update":
        (root / "statements").mkdir(exist_ok=True)
        for name in held.keys() - wanted.keys():
            (root / "statements" / f"{name}.txt").unlink()
        for name, record in wanted.items():
            (root / "statements" / f"{name}.txt").write_text(record)
        return 0
    changed = sorted(n for n in wanted.keys() | held.keys() if held.get(n) != wanted.get(n))
    for name in changed:
        old, new = (records.get(name, "").splitlines(True) for records in (held, wanted))
        file = f"statements/{name}.txt"
        sys.stdout.writelines(difflib.unified_diff(old, new, f"{file} (recorded)", f"{file} (now)"))
    if not changed:
        print(f"The published statements of {len(crates(root))} crates match statements/.")
        return 0
    for name in changed:  # The pinned commit is below every crate.
        users = [c for c in crates(root) if name == "rattle" or name in with_dependencies(root, c)[1:]]
        print(f"Changed: {name}. Published crates that depend on it: {', '.join(users) or 'none'}.")
    print(f"{len(changed)} published statements differ from statements/. If that is meant, give the reason in "
          "spec/motion.md and run:\n  docker compose run --rm py python tools/statements.py update\nAlso for merge conflicts.")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) == 2 else ""))
