"""The progress matrix for the progress log, from docs/status.toml.

    docker compose run --rm py python tools/status_matrix.py

Writes docs/media/status-{light,dark}.png (the current status) and docs/media/status-history-{light,dark}.gif (the
matrix filling in, one frame per milestone, with the cells that changed outlined).
"""
import textwrap
import tomllib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.animation import FuncAnimation, PillowWriter  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from theme import THEMES, apply_theme  # noqa: E402

STATES = {  # glyph, legend label
    "done": ("✓", "done"),
    "partial": ("◐", "partly"),
    "next": ("→", "next"),
    "planned": ("○", "planned"),
    "na": ("–", "not applicable"),
}


def load(path="docs/status.toml"):
    with open(path, "rb") as f:
        return tomllib.load(f)


def snapshots(cfg):
    """The matrix after each milestone: (milestone, {cell: (state, note)}, changed cells)."""
    cells, out = {}, []
    for m in cfg["milestone"]:
        m = dict(m, commit="this commit" if m["commit"] == "next" else m["commit"])
        changed = set()
        for key, val in m["set"].items():
            state, _, note = (x.strip() for x in val.partition("|"))
            assert state in STATES, f"{m['commit']}: unknown state {state!r}"
            cells[key] = (state, note)
            changed.add(key)
        out.append((m, dict(cells), changed))
    return out


def draw(ax, cfg, cells, changed, title, subtitle, theme):
    ax.clear()
    ax.set_axis_off()
    cols, phases = cfg["columns"], [p for p in cfg["phase"] if any(f"{p['id']}.{c}" in cells for c in cfg["columns"])]
    W, row_h = 21.0, 0.95
    H = 1.25 + row_h * len(cfg["phase"]) + 0.9
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.text(0.1, H - 0.28, title, fontsize=15, color=theme["text"], va="center")
    ax.text(0.1, H - 0.68, subtitle, fontsize=10.5, color=theme["text2"], va="center")
    x0, cw, top = 4.4, (W - 4.5) / len(cols), H - 1.25
    for j, t in enumerate(cfg["column_titles"]):
        ax.text(x0 + j * cw + cw / 2, top, t, fontsize=11, color=theme["text2"], ha="center", va="center")
    for i, p in enumerate(phases):
        y = top - row_h * (i + 1)
        ax.text(0.1, y, p["name"], fontsize=10.5, color=theme["text"], va="center")
        for j, c in enumerate(cols):
            state, note = cells.get(f"{p['id']}.{c}", ("planned", ""))
            fill, ink = theme["states"][state]
            glyph, _ = STATES[state]
            key = f"{p['id']}.{c}"
            ax.add_patch(FancyBboxPatch((x0 + j * cw + 0.06, y - 0.38), cw - 0.12, 0.76,
                                        boxstyle="round,pad=0,rounding_size=0.08", facecolor=fill,
                                        edgecolor=theme["text"] if key in changed else (theme["grid"] if state == "na" else fill),
                                        linewidth=2.2 if key in changed else 1))
            ax.text(x0 + j * cw + 0.22, y, glyph, fontsize=13, color=ink, va="center", fontweight="bold")
            ax.text(x0 + j * cw + 0.5, y, textwrap.fill(note, width=40),
                    fontsize=8.5, color=theme["text"], va="center", linespacing=1.15)
    lx = x0
    for state in ("done", "partial", "next", "planned"):
        fill, ink = theme["states"][state]
        glyph, label = STATES[state]
        ax.text(lx, 0.3, glyph, fontsize=12, color=ink, va="center", fontweight="bold")
        ax.text(lx + 0.3, 0.3, label, fontsize=10, color=theme["text2"], va="center")
        lx += 1.6
    ax.text(W - 0.1, 0.3, "outlined: changed by this commit", fontsize=10, color=theme["text2"], va="center",
            ha="right")


def main():
    cfg = load()
    snaps = snapshots(cfg)
    W, H = 21.0, 1.25 + 0.95 * len(cfg["phase"]) + 0.9
    frames = [k for k in range(len(snaps)) for _ in range(3)] + [len(snaps) - 1] * 9
    for theme_name, theme in THEMES.items():
        apply_theme(plt, theme)
        fig = plt.figure(figsize=(W, H), dpi=100)
        ax = fig.add_axes([0, 0, 1, 1])
        last, cells, changed = snaps[-1]
        draw(ax, cfg, cells, changed, "Progress: spec → Lean → verified binary → test evidence",
             f"latest: {last['commit']} · {last['label']}", theme)
        fig.savefig(f"docs/media/status-{theme_name}.png", facecolor=theme["surface"])

        def frame(k):
            m, cells, changed = snaps[k]
            draw(ax, cfg, cells, changed, f"Commit {k + 1} of {len(snaps)}: {m['commit']}", m["label"], theme)

        FuncAnimation(fig, frame, frames=frames).save(f"docs/media/status-history-{theme_name}.gif",
                                                       writer=PillowWriter(fps=2))
        plt.close(fig)


if __name__ == "__main__":
    main()
