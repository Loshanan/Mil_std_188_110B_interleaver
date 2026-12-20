"""Shared definitions for the interleaver test-vector scripts.

Used by write_order.py, read_order.py and gen_tv.py. Importing this module is
cheap: matplotlib is only imported when a plot is actually requested, so
gen_tv.py runs fine on a machine without a display.
"""
import argparse
import math

import numpy as np

# --------------------------------------------------------------------------
# Interleaver configuration
# --------------------------------------------------------------------------
ROWS = 40                       # interleaver matrix always has 40 rows
RATES = (150, 300, 600, 1200)   # modem bit rates (bps)
INTL_MODES = ("short", "long")


def max_col_for(rate, intl):
    """Number of matrix columns for a bit rate / interleaver setting.

    short: 18 (150/300/600 bps), 36 (1200 bps)
    long : 144 (150/300/600 bps), 288 (1200 bps)
    """
    max_col = 18
    if rate == 1200:
        max_col *= 2
    if intl == "long":
        max_col *= 8
    return max_col


def input_frames_per_output(intl):
    """FEC frames that fill one interleaver frame (short: 3, long: 24)."""
    return 3 if intl == "short" else 24


# --------------------------------------------------------------------------
# Order helpers
# --------------------------------------------------------------------------
def check_order(rows, cols, max_col, name="order"):
    """Raise ValueError unless every matrix cell is visited exactly once."""
    hits = np.zeros((ROWS, max_col), dtype=int)
    np.add.at(hits, (rows, cols), 1)
    if not (hits == 1).all():
        missed = int((hits == 0).sum())
        repeated = int((hits > 1).sum())
        raise ValueError(f"{name} (max_col={max_col}): {missed} cell(s) never "
                         f"visited, {repeated} cell(s) visited more than once")


def order_matrix(rows, cols, max_col):
    """Matrix whose cell value is the 1-based step at which it is visited."""
    mat = np.zeros((ROWS, max_col), dtype=int)
    mat[rows, cols] = np.arange(1, len(rows) + 1)
    return mat


# --------------------------------------------------------------------------
# Plotting (only used by the standalone write/read order scripts)
# --------------------------------------------------------------------------
MAX_LABELLED_COLS = 18      # step numbers are drawn only when this many
                            # columns (or fewer) are visible


def parse_col_range(text, max_col):
    """Parse 'START:END' (END exclusive, either side optional) into a tuple."""
    if text is None:
        return 0, max_col
    parts = text.split(":")
    if len(parts) != 2:
        raise ValueError("--cols must look like START:END, e.g. 0:18")
    try:
        start = int(parts[0]) if parts[0] else 0
        end = int(parts[1]) if parts[1] else max_col
    except ValueError:
        raise ValueError("--cols START and END must be integers") from None
    if not 0 <= start < end <= max_col:
        raise ValueError(f"--cols must satisfy 0 <= START < END <= {max_col} "
                         f"for this configuration")
    return start, end


def plot_order(rows, cols, max_col, title, col_range=None, save_path=None):
    """Heatmap of the visiting order; each cell's colour is its step number.

    Step numbers are printed inside the cells only while at most
    MAX_LABELLED_COLS columns are visible. In the interactive window the
    numbers appear automatically when you zoom in far enough, and hovering a
    cell shows its row, column and step. Returns the matplotlib figure.
    """
    import matplotlib
    matplotlib.use("Agg" if save_path else "TkAgg")   # file or Tk window
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    mat = order_matrix(rows, cols, max_col)
    c_start, c_end = col_range or (0, max_col)
    n_cols = c_end - c_start

    fig_w = 12 if n_cols > MAX_LABELLED_COLS else max(7, 0.65 * n_cols + 3)
    fig, ax = plt.subplots(figsize=(fig_w, 14))
    im = ax.imshow(
        mat[:, c_start:c_end],
        cmap="viridis",
        vmin=1, vmax=mat.size,          # same colours for every slice
        aspect="auto",
        interpolation="nearest",
        extent=(c_start - 0.5, c_end - 0.5, ROWS - 0.5, -0.5),
    )
    fig.colorbar(im, ax=ax, label="step number")
    ax.set_title(title)
    ax.set_xlabel("Matrix column index")
    ax.set_ylabel("Matrix row index")
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))

    # hover text: row, column and step instead of raw float coordinates
    def format_coord(x, y):
        c, r = int(round(x)), int(round(y))
        if 0 <= r < ROWS and 0 <= c < max_col:
            return f"row {r}, col {c}, step {mat[r, c]}"
        return ""
    ax.format_coord = format_coord
    im.format_cursor_data = lambda data: ""     # avoid a duplicate [value]

    # step numbers: redrawn whenever the view changes (zoom / pan)
    labels = []

    def redraw_labels(_ax=None):
        for text in labels:
            text.remove()
        labels.clear()
        x0, x1 = sorted(ax.get_xlim())
        y0, y1 = sorted(ax.get_ylim())
        c_lo, c_hi = max(c_start, math.ceil(x0)), min(c_end - 1, math.floor(x1))
        r_lo, r_hi = max(0, math.ceil(y0)), min(ROWS - 1, math.floor(y1))
        if (c_hi >= c_lo and r_hi >= r_lo
                and c_hi - c_lo + 1 <= MAX_LABELLED_COLS):
            for r in range(r_lo, r_hi + 1):
                for c in range(c_lo, c_hi + 1):
                    value = mat[r, c]
                    colour = "white" if float(im.norm(value)) < 0.5 else "black"
                    labels.append(ax.text(c, r, str(value), ha="center",
                                          va="center", fontsize=8, color=colour))
        fig.canvas.draw_idle()

    ax.callbacks.connect("xlim_changed", redraw_labels)
    ax.callbacks.connect("ylim_changed", redraw_labels)
    redraw_labels()

    if save_path:
        fig.savefig(save_path, dpi=100, bbox_inches="tight")
        print(f"Saved figure to {save_path}")
    else:
        if n_cols > MAX_LABELLED_COLS:
            print("Wide view: use the zoom tool to see step numbers, "
                  "hover a cell for its row/col/step.")
        plt.show()
    return fig


def view_order_main(kind, gen_order):
    """Command-line front end shared by write_order.py and read_order.py."""
    ap = argparse.ArgumentParser(
        description=f"Check and plot the interleaver {kind} order. The colour "
                    f"of each cell is the step at which it is {kind}.")
    ap.add_argument("--rate", type=int, choices=RATES, default=150, metavar="BPS",
                    help=f"bit rate, from {RATES} (default: 150)")
    ap.add_argument("--intl", choices=INTL_MODES, default="short",
                    help="interleaver setting (default: short)")
    ap.add_argument("--cols", metavar="START:END",
                    help="plot only these matrix columns (END exclusive), "
                         "e.g. 0:18; step numbers are shown when 18 or fewer")
    ap.add_argument("--save", metavar="PNG",
                    help="save the figure to this file instead of opening a window")
    args = ap.parse_args()

    max_col = max_col_for(args.rate, args.intl)
    try:
        col_range = parse_col_range(args.cols, max_col)
    except ValueError as err:
        ap.error(str(err))

    rows, cols = gen_order(max_col)
    config = f"{args.rate} bps {args.intl}, max_col={max_col}"
    check_order(rows, cols, max_col, name=f"{kind} order")
    print(f"{kind.capitalize()} order OK ({config}): all {ROWS * max_col} "
          f"cells visited exactly once")

    title = f"Interleaver {kind} order ({config})"
    if args.cols:
        title += f", columns {col_range[0]}:{col_range[1]}"
    plot_order(rows, cols, max_col, title, col_range=col_range,
               save_path=args.save)
