"""The same axes and colours for each plate. Run a plate directly in the py service."""
from pathlib import Path
import sys
import matplotlib as mpl
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def draw(name, rows, plot):
    for mode, bg, ink, blue, orange in [
        ("light", "#fcfbf7", "#203149", "#006e85", "#b54316"),
        ("dark", "#121c2c", "#e7edf5", "#5fdfed", "#ffae73"),
    ]:
        with mpl.rc_context({
            "figure.facecolor": bg, "axes.facecolor": bg, "axes.edgecolor": ink,
            "text.color": ink, "axes.labelcolor": ink, "xtick.color": ink, "ytick.color": ink,
            "grid.color": ink, "grid.alpha": .13, "axes.grid": True, "axes.axisbelow": True,
            "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 2.6,
            "font.size": 12, "svg.hashsalt": name, "legend.frameon": False,
        }):
            fig, axs = plt.subplots(rows, 1, figsize=(8, 1.95*rows+1.6),
                                    squeeze=False, layout="constrained")
            plot(axs[:, 0], blue, orange)
            fig.savefig(Path(__file__).with_name(f"{name}-{mode}.svg"), metadata={"Date": None})
            path = Path(__file__).with_name(f"{name}-{mode}.svg")
            path.write_text("".join(line.rstrip()+"\n" for line in path.read_text().splitlines()))
            plt.close(fig)
