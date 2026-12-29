"""Create a poster-ready confusion matrix for the Pico 2 W edge model."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/groningen_results/fig_confusion_matrix_custom.png"
LABELS = ["LOW", "MEDIUM", "HIGH", "EMERGENCY"]

# Rows are predicted classes; columns are true classes.
CONFUSION = np.asarray(
    [
        [14263, 503, 303, 0],
        [1187, 1457, 651, 135],
        [668, 842, 2943, 283],
        [0, 0, 36, 1390],
    ],
    dtype=int,
)
COLORS = [
    "#FFFFFF",
    "#EBF3FA",
    "#CBE4E3",
    "#7CB0B2",
    "#4A8099",
    "#1B4355",
    "#081B29",
]


def main() -> None:
    expected_total = 24_661
    expected_correct = 20_053
    if int(CONFUSION.sum()) != expected_total:
        raise ValueError("Confusion matrix total does not match the held-out sample count")
    if int(np.trace(CONFUSION)) != expected_correct:
        raise ValueError("Confusion matrix diagonal does not match the correct prediction count")

    cmap = LinearSegmentedColormap.from_list("ulcers_shield_poster", COLORS)
    max_val = int(CONFUSION.max())
    fig, ax = plt.subplots(figsize=(8.2, 7.2), constrained_layout=True)
    image = ax.imshow(CONFUSION, cmap=cmap, vmin=0, vmax=max_val, interpolation="nearest")

    ax.set_title("Confusion Matrix", pad=18)
    ax.set_xlabel("True", labelpad=12)
    ax.set_ylabel("Predicted", labelpad=12)
    ax.set_xticks(range(len(LABELS)), labels=LABELS, rotation=90)
    ax.set_yticks(range(len(LABELS)), labels=LABELS)
    ax.tick_params(axis="y", labelrotation=0)
    for spine in ax.spines.values():
        spine.set_visible(False)

    threshold = max_val * 0.45
    for row in range(CONFUSION.shape[0]):
        for col in range(CONFUSION.shape[1]):
            val = int(CONFUSION[row, col])
            text_color = "#FFFFFF" if val > threshold else "#081B29"
            ax.text(
                col,
                row,
                f"{val:,}",
                ha="center",
                va="center",
                color=text_color,
                fontsize=12,
                fontweight="bold",
            )

    cbar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.05)
    cbar.outline.set_visible(False)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {OUTPUT}")
    print(f"Matrix total: {int(CONFUSION.sum()):,}; correct: {int(np.trace(CONFUSION)):,} / {expected_total:,}")


if __name__ == "__main__":
    main()
