"""The README's figures, drawn from the answers of the verified binaries. Run it through tools/readme_figures.sh.

    cases     write every binary's test cases, plus the three moves the first figure shows, to build/readme/
    measure   check every answer strictly, compare its duration with the exact optimum, write docs/readme-figures.json
    plot      draw docs/media/{moves,accuracy}-{light,dark}.png from that JSON

`plot` needs only the committed JSON, so the figures can be restyled without the binaries.
"""
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal, getcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
WORK, DATA, MEDIA = ROOT / "build/readme", ROOT / "docs/readme-figures.json", ROOT / "docs/media"

# program: (name, case generator, proved bound on |T - T*|: a in a * 2^-52 * T* + b * 2^-1074, b)
PROGRAMS = {
    "velocity": ("Velocity", ["cases.py"], 2, 1),
    "position": ("Position, rest to rest", ["cases_duration.py", "position", "--profiles"], 8, 1),
    "scurve": ("Velocity, jerk limit", ["cases_duration.py", "jerk", "--profiles"], 8, 1),
    "position_jerk": ("Position, jerk limit, rest to rest", ["pjerk.py", "cases", "--profiles"], 8, 1),
    "brake": ("Guaranteed stop", ["brake.py", "cases", "--profiles"], 8, 4),
    "velocity_state": ("Velocity, any state", ["vstate.py", "cases"], 1, 3),
    "position_state": ("Position, any state", ["pstate.py", "cases"], 1, 3),
    "position_jerk_state": ("Position, jerk limit, moving states", ["pjstate.py", "cases"], 1, 4),
}
# The moves in the first figure: (program, title, input row after the id, start (v, a), limits (v, a, j)).
MOVES = [
    ("position_jerk", "Rest to rest, 1 m", "position 1 1 3 20 0", (0, 0), (1, 3, 20)),
    ("position_jerk_state", "Moving start, target behind", "pjstate -0.3 0.8 -0.4 1 3 20", (.8, 0), (1, 3, 20)),
    ("brake", "Emergency stop, still speeding up", "brake 0.7 2 3 20 1", (.7, 2), (1, 3, 20)),
]


def phases(program, f):
    """The returned profile as (duration, jerk) pairs; the last value of the format is in each crate's spec."""
    if program == "brake":
        return list(zip(f[:8:2], f[1:8:2]))
    r1, h1, c, r2, h2, k = (f[0], f[1], f[2], f[0], f[1], f[3]) if program == "position_jerk" else f[:6]
    return list(zip((r1, h1, r1, c, r2, h2, r2), (k, 0., -k, 0., -k, 0., k)))


def write_cases():
    WORK.mkdir(parents=True, exist_ok=True)
    for program, (_, command, *_) in PROGRAMS.items():
        text = subprocess.run([sys.executable, f"tests/{command[0]}", *command[1:]], cwd=ROOT, check=True,
                              capture_output=True, text=True).stdout
        moves = [f"readme_move {row}\n" for p, _, row, *_ in MOVES if p == program]
        (WORK / f"{program}.txt").write_text(text + "".join(moves))


def optimum(program, x):
    """T* from the spec's closed form, in high precision, by the reference each problem's tests use."""
    import check
    import check_duration
    import check_profiles
    import pjerk
    import pstate
    import ruckig_plots
    import vstate
    if program == "velocity":
        t = check.t_star(*x[:4])
        return Decimal(t.numerator) / Decimal(t.denominator)
    if program == "position":
        return check_duration.t_star(*x[:3])
    if program == "scurve":
        return check_duration.t_star(abs(Decimal(x[1]) - Decimal(x[0])), x[2], x[3])
    if program == "position_jerk":
        return pjerk.t_star(*x[:4])[0]
    if program == "brake":
        return ruckig_plots.stop_optimum(*x[:4])
    if program == "velocity_state":
        return vstate.t_star_dec(*x)
    if program == "position_state":
        return pstate.t_star(*x)
    return check_profiles._t_star_dec(*x)


def duration(program, f):
    f = [Decimal(v) for v in f]
    if program in ("velocity", "position", "scurve"):
        return f[0]
    if program == "position_jerk":
        return 4 * f[0] + 2 * f[1] + f[2]
    if program == "brake":
        return f[0] + f[2] + f[4] + f[6]
    if program == "position_jerk_state":
        return 2 * f[0] + f[1] + f[2] + 2 * f[3] + f[4]
    return f[0] + f[1] + f[2]


def measure_chunk(job):
    program, pairs, a, b = job
    getcontext().prec = 100
    eps, eta = Decimal(a) / 2 ** 52, Decimal(b) * Decimal(2) ** -1074
    shares = []
    for x, f in pairs:
        best = optimum(program, x)
        shares.append(float(abs(duration(program, f) - best) / (eps * best + eta)))
    return shares


def measure_program(program, pool):
    name, _, a, b = PROGRAMS[program]
    cases, results = {}, {}
    for line in (WORK / f"{program}.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            i, kind, *x = line.split()
            cases[i] = (kind, [float(v) for v in x])
    for line in (WORK / f"{program}.out").read_text().splitlines():
        i, status, *f = line.split()
        results[i] = (status, [float(v) for v in f])
    assert cases.keys() == results.keys(), program
    # A prescribed duration has no optimum to compare with: only the fastest motions are measured.
    timed = [i for i, (kind, x) in cases.items() if results[i][0] == "ok" and i != "readme_move"
             and not (program == "velocity" and kind != "fastest")
             and not (program in ("position", "scurve") and x[4] != 0)]
    pairs = [(cases[i][1], results[i][1]) for i in timed]
    jobs = [(program, pairs[k:k + 1000], a, b) for k in range(0, len(pairs), 1000)]
    shares = sorted(s for chunk in pool.map(measure_chunk, jobs) for s in chunk)
    assert shares[-1] <= 1, f"{program}: outside its proved bound"
    row = {"name": name, "cases": len(cases) - ("readme_move" in cases), "timed": len(shares),
           "bound": [a, b], "median": shares[len(shares) // 2], "p99": shares[int(.99 * len(shares))],
           "worst": shares[-1]}
    return row, results.get("readme_move")


def strict(program):
    script = ["check.py"] if program == "velocity" else ["check_profiles.py", program]
    run = subprocess.run([sys.executable, f"tests/{script[0]}", *script[1:], f"build/readme/{program}.txt",
                          f"build/readme/{program}.out", "--strict"], cwd=ROOT, capture_output=True, text=True)
    if run.returncode:
        raise SystemExit(f"{program} failed its strict check:\n{run.stdout[-2000:]}{run.stderr[-2000:]}")


def measure():
    sha = dict(line.split() for line in (WORK / "sha256").read_text().splitlines())
    data = {"programs": {}, "moves": []}
    with ProcessPoolExecutor(6) as pool:
        list(pool.map(strict, PROGRAMS))
        for program in PROGRAMS:
            row, move = measure_program(program, pool)
            data["programs"][program] = {**row, "sha256": sha[program]}
            print(f"{program:20} {row['cases']:6} cases passed, worst {100 * row['worst']:.0f} % of the proved bound")
            for p, title, case, start, limits in MOVES:
                if p == program:
                    data["moves"].append({"program": p, "title": title, "input": case, "start": start,
                                          "limits": limits, "phases": phases(p, move[1])})
    data["moves"].sort(key=lambda m: [t for _, t, *_ in MOVES].index(m["title"]))
    DATA.write_text(json.dumps(data, indent=1) + "\n")


THEMES = {  # surface, text, secondary text, grid, line, limit
    "light": ("#ffffff", "#1f2328", "#59636e", "#e4e7eb", "#1f6fd1", "#c2410c"),
    "dark": ("#0d1117", "#f0f6fc", "#9198a1", "#2a313c", "#5aa2f7", "#f0883e"),
}


def replay(move, n=200):
    """Velocity, acceleration and jerk along the returned phases, integrated exactly (constant jerk per phase)."""
    import numpy as np
    t0, (v, a), out = 0., move["start"], []
    for d, j in move["phases"]:
        if d > 0:
            s = np.linspace(0, d, n)
            out.append((t0 + s, v + a * s + j * s * s / 2, a + j * s, np.full(n, j)))
            t0, v, a = t0 + d, v + a * d + j * d * d / 2, a + j * d
    return [np.concatenate(c) for c in zip(*out)]


def plot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    data = json.loads(DATA.read_text())
    for theme, (surface, text, text2, grid, blue, orange) in THEMES.items():
        plt.rcParams.update({
            "font.family": "DejaVu Sans", "font.size": 12, "figure.facecolor": surface, "axes.facecolor": surface,
            "axes.edgecolor": grid, "axes.labelcolor": text2, "xtick.color": text2, "ytick.color": text2,
            "text.color": text, "axes.spines.top": False, "axes.spines.right": False})

        fig, axes = plt.subplots(3, 3, figsize=(12, 6.6), dpi=150, sharex="col", sharey="row")
        fig.subplots_adjust(left=.085, right=.985, top=.9, bottom=.09, wspace=.08, hspace=.14)
        for col, move in enumerate(data["moves"]):
            t, *curves = replay(move)
            axes[0, col].set_title(move["title"], loc="left", fontsize=13, color=text, pad=10)
            for row, (y, limit) in enumerate(zip(curves, move["limits"])):
                ax = axes[row, col]
                ax.grid(color=grid, linewidth=.8)
                ax.set_axisbelow(True)
                ax.tick_params(length=0)
                for side in (-limit, limit):
                    ax.axhline(side, color=orange, linewidth=1.4, linestyle=(0, (5, 3)))
                ax.plot(t, y, color=blue, linewidth=2.6, solid_joinstyle="round")
                ax.set_ylim(-1.25 * limit, 1.25 * limit)
                ax.set_yticks([-limit, 0, limit])
                ax.set_xlim(0, t[-1])
            axes[2, col].set_xlabel(f"time [s], done at {t[-1]:.3f} s")
        for ax, label in zip(axes[:, 0], ("velocity\n[m/s]", "acceleration\n[m/s²]", "jerk\n[m/s³]")):
            ax.set_ylabel(label)
        axes[0, 0].text(.02, 1.06, "limit", color=orange, fontsize=11, va="bottom")
        fig.savefig(MEDIA / f"moves-{theme}.png")
        plt.close(fig)

        rows = list(data["programs"].values())
        fig, ax = plt.subplots(figsize=(12, 4.6), dpi=150)
        fig.subplots_adjust(left=.29, right=.965, top=.87, bottom=.13)
        ax.set_xlim(0, 104)
        ax.set_ylim(len(rows) - .5, -.6)
        ax.grid(axis="x", color=grid, linewidth=.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        ax.spines["left"].set_visible(False)
        ax.axvline(100, color=orange, linewidth=2)
        ax.text(100, -.75, "proved bound", color=orange, ha="right", va="bottom")
        for y, r in enumerate(rows):
            ax.plot([0, 100 * r["worst"]], [y, y], color=blue, linewidth=2.5, alpha=.45, solid_capstyle="butt")
            ax.plot(100 * r["median"], y, "|", color=blue, markersize=15, markeredgewidth=3)
            ax.plot(100 * r["worst"], y, "o", color=blue, markersize=10)
        ax.text(0, -.75, "bar: middle case     dot: worst case", color=text2, va="bottom")
        ax.set_yticks(range(len(rows)), [r["name"] for r in rows])
        ax.tick_params(axis="y", labelcolor=text, labelsize=12)
        ax.set_xticks(range(0, 101, 20), [f"{x} %" for x in range(0, 101, 20)])
        ax.set_xlabel("error in the duration, as a share of the largest error the proof allows")
        fig.savefig(MEDIA / f"accuracy-{theme}.png")
        plt.close(fig)


if __name__ == "__main__":
    {"cases": write_cases, "measure": measure, "plot": plot}[sys.argv[1]]()
