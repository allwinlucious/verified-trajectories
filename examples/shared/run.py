"""Plan, check and draw one demo. Called by run.sh inside the demo image:

    python examples/shared/run.py NAME              check every sample, then write media/NAME-light.gif and NAME-dark.gif
    python examples/shared/run.py NAME --check      only the checks
    python examples/shared/run.py NAME --still 1.5  frames as PNGs in build/examples/NAME/
    python examples/shared/run.py NAME --theme dark only render the dark version (light, dark or both)
    python examples/shared/run.py NAME --requests   the lines for the verified binaries, into build/examples/solver/
    python examples/shared/run.py NAME --record     their answers, into examples/NAME/answers.json
"""
import argparse
import importlib
import json
import os
import sys
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1]
sys.path[0] = str(EXAMPLES)

from shared.scene import prepare, ranges  # noqa: E402

NAMES = ["rail", "two_joint_arm", "gantry", "franka", "humanoid"]
SOLVER = EXAMPLES.parent / "build" / "examples" / "solver"


def requests(name):
    """What the demo asks each verified program, in order."""
    module = importlib.import_module(f"{name}.demo")
    if hasattr(module, "requests"):                # a demo that plans on its own
        return module.requests()
    demo, lines = module.build(), {}
    state = demo.start
    for move in demo.moves:
        program, line, _ = demo.planner.request(state, move.target, move.limits or demo.limits)
        lines.setdefault(program, []).append(line)
        state = move.target
    return demo, lines


def write_requests(name):
    SOLVER.mkdir(parents=True, exist_ok=True)
    for old in SOLVER.iterdir():
        old.unlink()
    for program, lines in requests(name)[1].items():
        (SOLVER / f"{program}.txt").write_text("".join(f"{i} {line}\n" for i, line in enumerate(lines)))


def record(name):
    demo, asked = requests(name)
    measured = json.loads((EXAMPLES.parent / "docs" / "data" / "readme-figures.json").read_text())["programs"]
    measured = {row.get("binary", name): row for name, row in measured.items()}
    sums = dict(line.split() for line in (SOLVER / "sha256").read_text().splitlines())
    answers = {}
    for program, lines in asked.items():
        rows = dict(row.split(maxsplit=1) for row in (SOLVER / f"{program}.out").read_text().splitlines())
        answers[program] = {line: rows[str(i)] for i, line in enumerate(lines)}
        note = ""
        if program in measured:
            same = sums[program] == measured[program]["sha256"]
            note = (", the one measured in docs/data/readme-figures.json" if same else
                    ", NOT the one measured in docs/data/readme-figures.json")
        print(f"{program}: {len(lines)} answers from binary {sums[program][:12]}...{note}")
    if demo.planner.answers and demo.planner.answers != answers:
        print("the answers differ from the recorded ones")
    demo.planner.path.write_text(json.dumps({"sha256": sums, "answers": answers}, indent=1) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=NAMES + ["delta"])     # delta: only --requests and --record
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--requests", action="store_true")
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--still", type=float, nargs="+")
    parser.add_argument("--theme", choices=["light", "dark", "both"], default="both")
    options = parser.parse_args()
    if options.requests:
        return write_requests(options.name)
    if options.record:
        return record(options.name)
    demo, timeline = prepare(options.name)
    report = timeline.check(ranges(demo.model, demo.joints))
    text = json.dumps(report, indent=1)
    print(text)
    (EXAMPLES / options.name / "checks.json").write_text(text + "\n")
    if options.check:
        return
    from shared import render
    themes = ("light", "dark") if options.theme == "both" else (options.theme,)
    if options.still:
        for theme in themes:
            render.stills(options.name, options.still, EXAMPLES.parent / "build" / "examples" / options.name, theme)
        return
    workers = min(6, os.cpu_count() or 1)
    for theme in themes:
        out = EXAMPLES / "media" / f"{options.name}-{theme}.gif"
        size = render.gif(options.name, timeline.duration, out, workers, theme)
        print(f"{out.relative_to(EXAMPLES.parent)}: {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
