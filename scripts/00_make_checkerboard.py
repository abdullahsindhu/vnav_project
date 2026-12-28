#!/usr/bin/env python3
"""Step 00: generate the printable checkerboard calibration targets.

Reads the `checkerboard` section of config.yaml and writes one PDF per target.
The PDF page has the exact paper size and the squares have the exact size in
millimetres, so printing at 100 % scale ("actual size") gives a known pattern.

Run from the repository root:
    python scripts/00_make_checkerboard.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # draw to files only, no window needed
import matplotlib.pyplot as plt
import yaml
from matplotlib.patches import Rectangle

# The repository root: this file is in scripts/, so go two levels up.
REPO_ROOT = Path(__file__).resolve().parent.parent
# Matplotlib measures figure sizes in inches; we work in millimetres.
MM_PER_INCH = 25.4
PAPER_MM = {"A4": (297.0, 210.0), "A3": (420.0, 297.0)}  # landscape (width, height)


def draw_checkerboard(paper, square_mm, inner_cols, inner_rows):
    """Return a Matplotlib figure of one checkerboard page, drawn in millimetres."""
    # Size of the sheet and of the board, all in millimetres.
    page_w, page_h = PAPER_MM[paper]
    n_cols, n_rows = inner_cols + 1, inner_rows + 1      # squares = inner corners + 1
    board_w, board_h = n_cols * square_mm, n_rows * square_mm
    x0, y0 = (page_w - board_w) / 2, (page_h - board_h) / 2  # centre the board
    # A printer cannot print up to the paper edge: stop if the margin would be below 10 mm.
    if min(x0, y0) < 10:
        raise ValueError(f"{square_mm} mm squares leave less than 10 mm margin on {paper}")

    # Figure = the sheet of paper. Matplotlib wants inches; the axes then cover
    # the whole page with data units of 1 mm, so a 25 x 25 rectangle is 25 mm.
    fig = plt.figure(figsize=(page_w / MM_PER_INCH, page_h / MM_PER_INCH))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, page_w)
    ax.set_ylim(0, page_h)
    ax.axis("off")

    # Draw only the black squares; the white ones are the paper itself.
    for row in range(n_rows):
        for col in range(n_cols):
            if (row + col) % 2 == 0:  # every other square is black
                ax.add_patch(Rectangle((x0 + col * square_mm, y0 + row * square_mm),
                                       square_mm, square_mm, color="black", linewidth=0))

    # 100 mm reference bar in the bottom margin, to check the print scale with a ruler.
    bar_y = y0 / 2
    ax.plot([x0, x0 + 100], [bar_y, bar_y], color="0.4", linewidth=0.6)
    for x in (x0, x0 + 100):
        ax.plot([x, x], [bar_y - 1.5, bar_y + 1.5], color="0.4", linewidth=0.6)
    label = (f"this bar = 100 mm   |   {inner_cols} x {inner_rows} inner corners, "
             f"{square_mm:g} mm squares, {paper} landscape   |   print at 100 % (actual size)")
    ax.text(x0 + 104, bar_y, label, fontsize=6.5, color="0.4", va="center")
    return fig


def main():
    # The board size and the list of PDFs to make come from config.yaml.
    cfg = yaml.safe_load((REPO_ROOT / "config.yaml").read_text())["checkerboard"]
    inner_cols, inner_rows = cfg["inner_corners"]
    # One PDF per paper size (A4 and A3).
    for target in cfg["targets"]:
        fig = draw_checkerboard(target["paper"], target["square_mm"], inner_cols, inner_rows)
        out = REPO_ROOT / target["file"]
        out.parent.mkdir(parents=True, exist_ok=True)
        # No bbox_inches="tight": that would change the page size.
        # CreationDate=None keeps the file identical from run to run.
        fig.savefig(out, metadata={"CreationDate": None})
        plt.close(fig)
        print(f"wrote {out.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
