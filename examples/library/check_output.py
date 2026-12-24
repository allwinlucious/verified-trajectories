"""Checks what an example prints: check_output.py move|loop, then the lines of Python, C++ and Rust."""
import sys

MOVE = [1.4833333333333332, 0.2583333333333333, 0.9999999999999999, 0.0]   # as the README says

if len(sys.argv) != 5 or sys.argv[1] not in ("move", "loop"):
    sys.exit("expected move or loop, and the lines of Python, C++ and Rust")
example, *lines = sys.argv[1:]
print(example)
for name, line in zip(("Python", "C++", "Rust"), lines):
    print(f"{name + ':':7} {line}")
rows = [list(map(float, line.split())) for line in lines]
if rows[1:] != rows[:-1]:
    sys.exit(f"{example}: the three languages differ")
if example == "move" and rows[0] != MOVE:
    sys.exit(f"move: expected {MOVE}")
if example == "loop" and rows[0][2:] != [0.0, 0.0]:
    sys.exit("loop: does not end at rest")
