"""Colour themes for the docs figures, matching GitHub's light and dark pages."""
THEMES = {
    "light": {
        "surface": "#ffffff",
        "text": "#1f2328",
        "text2": "#59636e",
        "grid": "#e4e7eb",
        "faint": "#c9ced4",
        "limit": "#59636e",
        "series": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"],
        "cone": "#cce3fd",
        "fill": "#e8f8f4",
        "states": {
            "done": ("#d9f4ec", "#00805f"),
            "partial": ("#fde9dc", "#b64a12"),
            "next": ("#dceafb", "#1b66bd"),
            "planned": ("#f3f3f3", "#8a8a8a"),
            "na": ("#ffffff", "#8a8a8a"),
        },
    },
    "dark": {
        "surface": "#0d1117",
        "text": "#f0f6fc",
        "text2": "#9198a1",
        "grid": "#2a313c",
        "faint": "#4b5563",
        "limit": "#f0883e",
        "series": ["#5aa2f7", "#f0883e", "#2dcc9f", "#e3b341", "#f778ba", "#3fb950", "#a371f7"],
        "cone": "#1b3550",
        "fill": "#12261f",
        "states": {
            "done": ("#103a2d", "#3fb950"),
            "partial": ("#3d2317", "#f0883e"),
            "next": ("#122a44", "#5aa2f7"),
            "planned": ("#21262d", "#9198a1"),
            "na": ("#0d1117", "#9198a1"),
        },
    },
}


def apply_theme(plt, theme, font_size=11):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": font_size, "axes.edgecolor": theme["grid"],
        "axes.labelcolor": theme["text2"], "xtick.color": theme["text2"], "ytick.color": theme["text2"],
        "text.color": theme["text"], "axes.spines.top": False, "axes.spines.right": False,
        "figure.facecolor": theme["surface"], "axes.facecolor": theme["surface"],
    })
