"""Checks what move.py, move.cpp and move.rs print, given in that order."""
import sys

EXPECTED = [1.4833333333333332, 0.2583333333333333, 0.9999999999999999, 0.0]   # as the README says

if len(sys.argv) != 4:
    sys.exit("expected the lines of Python, C++ and Rust")
for name, line in zip(("Python", "C++", "Rust"), sys.argv[1:]):
    print(f"{name + ':':7} {line}")
    if list(map(float, line.split())) != EXPECTED:
        sys.exit(f"expected {EXPECTED}, got {line!r}")
