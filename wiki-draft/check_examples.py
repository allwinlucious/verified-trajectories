"""Run each chapter program in a fresh interpreter and compare the printed lines."""
from difflib import unified_diff
from pathlib import Path
import re
import subprocess
import sys


def main():
    count = 0
    for chapter in sorted(Path(__file__).parent.glob("[0-9][0-9]-*.md")):
        text = chapter.read_text()
        examples = re.findall(r"```python\n(.*?)```\n\n```text\n(.*?)```", text, re.S)
        if len(examples) != text.count("```python\n"):
            raise SystemExit(f"Missing output in {chapter.name}")
        for source, expected in examples:
            actual = subprocess.check_output([sys.executable, "-c", source], text=True)
            if actual != expected:
                raise SystemExit("".join(unified_diff(expected.splitlines(True), actual.splitlines(True),
                                                      chapter.name, "current run")))
            count += 1
    print(f"{count} examples match their printed output.")


if __name__ == "__main__":
    main()
