"""Translate just the ordered-field table in DirectionalTable.lean to AnTT.

`rows`, the pair of both directions at one target, is left out: the contract
asks each direction (`side`) at a target of its own.

The only change in arithmetic is x / n -> x * (1 // n), n a positive
power of two. Strict comparisons reverse a non-strict comparison. Check
the generated file in the checker tests so that edits on either side count.
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / 'lean/Trajectories/DirectionalTable.lean'
OUTPUT = ROOT / 'rattle/fixed_duration_general/specs/DirectionalTable.antt'
PRECEDENCE = {'∧': 1, '&&': 1, '≤': 2, '<': 2, '+': 3, '-': 3, '*': 4, '/': 4}
HEADER = """-- From Trajectories/DirectionalTable.lean by tools/directional_table.py.
from reals.Rational.Rat use ℚ, leb, neg, ◌*◌, ◌+◌, ◌-◌, ◌//◌
from std.Bool use Bool, cond, false, not, true
from Prim.Native.Nat use ℕ
from Rattle.position_jerk_general.specs.Model use also
"""


class Table:
    def __init__(self):
        body = TABLE.read_text().split('section Table\n')[1].split('end Table')[0]
        body = re.sub(r'/--.*?-/', '', body, flags=re.S)
        self.tokens = re.findall(r':=|&&|\w+|\S', body[body.index('def '):])
        self.arity = {'decide': 1}
        self.variables = set()

    def take(self, expected=None):
        value = self.tokens.pop(0)
        if expected is not None and value != expected:
            raise ValueError(f'expected {expected}, got {value}')
        return value

    def expression(self, least=0):
        name = self.take()
        if name == 'let':
            var = self.take()
            self.take(':=')
            value = self.expression()
            self.variables.add(var)
            tree = ('let', var, value, self.expression())
        elif name == 'if':
            test = self.expression()
            self.take('then')
            yes = self.expression()
            self.take('else')
            tree = ('if', test, yes, self.expression())
        elif name == '(':
            tree = self.expression()
            if self.tokens[0] == ',':
                self.take(',')
                tree = ('pair', tree, self.expression())
            self.take(')')
        elif name in ('-', '!'):
            tree = ('neg' if name == '-' else 'not', self.expression(5))
        elif name in self.arity:
            tree = (name, *(self.expression(5) for _ in range(self.arity[name])))
        elif name in self.variables or name.isdigit() or name in ('true', 'false'):
            tree = name
        else:
            raise ValueError(name)
        while self.tokens and PRECEDENCE.get(self.tokens[0], -1) >= least:
            op = self.take()
            tree = (op, tree, self.expression(PRECEDENCE[op] + (op not in ('∧', '&&'))))
        return tree

    def definitions(self):
        while self.tokens:
            self.take('def')
            name = self.take()
            args = {}
            while self.tokens[0] == '(':
                self.take()
                group = []
                while self.tokens[0] != ':':
                    group.append(self.take())
                self.take(':')
                args.update(dict.fromkeys(group, self.take()))
                self.take(')')
            self.take(':')
            result = []
            while self.tokens[0] != ':=':
                result.append(self.take())
            self.take()
            self.variables = set(args)
            tree = self.expression()
            self.arity[name] = len(args)
            yield name, args, ' '.join(result), tree


def antt(tree, kind='K', indent='    '):
    if isinstance(tree, str):
        return f'({tree} // 1)' if kind == 'K' and tree.isdigit() else tree
    op, *args = tree
    if op == 'let':
        var, value, tail = args
        return f'let {var} = {antt(value)} in\n{indent}{antt(tail, kind, indent)}'
    if op == 'if':
        test, yes, no = args
        deeper = indent + '  '
        return (f'(cond {antt(test, "Bool")}\n{deeper}{antt(yes, kind, deeper)}'
                f'\n{deeper}{antt(no, kind, deeper)})')
    if op == 'decide':
        return antt(args[0], 'Bool')
    if op == '/':
        if args[1] not in ('2', '4'):
            raise ValueError(tree)
        return f'({antt(args[0])} * (1 // {args[1]}))'
    if op in ('+', '-', '*'):
        return f'({antt(args[0])} {op} {antt(args[1])})'
    if op == '<':
        return f'(not (leb {antt(args[1])} {antt(args[0])}))'
    call = {'≤': 'leb', '∧': 'also', '&&': 'also', 'neg': 'neg', 'not': 'not'}.get(op, 'exact_' + op)
    values = [antt(arg, 'ℕ' if op == 'rational' and i == 0 else 'K') for i, arg in enumerate(args)]
    return '(' + ' '.join([call, *values]) + ')'


def generate():
    lines = [HEADER]
    for name, args, result, tree in Table().definitions():
        if name == 'rows':
            continue
        signature = ' → '.join([*args.values(), result]).replace('K', 'ℚ')
        lines.extend([f"unfoldable pub exact_{name} : {signature}",
                      f"exact_{name} {' '.join(args)} =", '    ' + antt(tree, result), ''])
    return '\n'.join(lines)


if __name__ == '__main__':
    OUTPUT.write_text(generate())
