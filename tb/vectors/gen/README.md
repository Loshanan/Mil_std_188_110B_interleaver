# Interleaver test-vector generator

Generates golden input/output vectors for the HF modem block interleaver
(MIL-STD-188-110B style, 40-row matrix) for every bit rate and interleaver
setting.

## Files

| File | Purpose |
|---|---|
| `gen_tv.py` | Main script: generates `in.csv` / `out.csv` for each configuration |
| `write_order.py` | Write (load) order of the interleaver matrix. Importable, or run on its own |
| `read_order.py` | Read (fetch) order of the interleaver matrix. Importable, or run on its own |
| `intl_common.py` | Shared constants, `max_col` per configuration, order checking and plotting |

Requirements are listed in `requirements.txt` (see [Installation](#installation)).
`matplotlib` is needed only for the standalone order plots (`write_order.py`,
`read_order.py`); `gen_tv.py` never imports it.

## Installation

Python 3 is required. Installing into a virtual environment keeps the packages
away from your system Python (recommended on Ubuntu/Kubuntu, which blocks
system-wide `pip install`):

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Next time, only `source .venv/bin/activate` is needed before running the
scripts; `deactivate` leaves the environment.

| Package | Needed by |
|---|---|
| `numpy`, `pandas` | `gen_tv.py` |
| `matplotlib` | `write_order.py`, `read_order.py` (plots only) |

Notes for Ubuntu/Kubuntu:

- If `python3 -m venv` fails, install the venv package first:
  `sudo apt install python3-venv`.
- The interactive plot window uses matplotlib's Tk backend, which needs
  `tkinter`. It cannot be installed with pip: `sudo apt install python3-tk`.
  Without it, use `--save file.png` to write the plot to a file instead.

## Generating test vectors

```
python gen_tv.py --seed 123456 --frames 5
```

| Option | Default | Meaning |
|---|---|---|
| `--seed N` | `123456` | Random seed for the data bits |
| `--frames N` | `5` | Interleaver frames generated per configuration (must be >= 1) |
| `--rate BPS [BPS ...]` | all | Subset of `150 300 600 1200` |
| `--intl {short,long} ...` | both | Subset of interleaver settings |
| `--out-dir DIR` | `../golden` (next to the script's parent folder) | Output root |

Examples:

```
python gen_tv.py                                        # defaults: all 8 configs, 5 frames
python gen_tv.py --seed 7 --frames 2                    # all configs, other seed
python gen_tv.py --rate 600 1200 --intl short           # only 600_short and 1200_short
python gen_tv.py --out-dir /tmp/golden_test             # write somewhere else
```

### Output

```
golden/
  150_short/   in.csv  out.csv
  150_long/    in.csv  out.csv
  300_short/   ...
  ...
  1200_long/   in.csv  out.csv
```

`in.csv` is the interleaver input and `out.csv` is the expected interleaver
output. Both look like this:

```
# seed: 123456
data,sop,eop
0,1,0
1,0,0
...
```

- **Line 1** is `# seed: <seed>`, the value passed with `--seed`.
- **Line 2** is the column header `data,sop,eop`.
- One row per bit. All frames of a configuration are stacked one after another.
- `in.csv`: `sop`/`eop` mark each FEC frame (short: 3 per interleaver frame,
  long: 24 per interleaver frame).
- `out.csv`: one `sop` and one `eop` per interleaver frame.

Frame sizes (bits per interleaver frame): 720 (short, 150/300/600),
1440 (short, 1200), 5760 (long, 150/300/600), 11520 (long, 1200).

### Reading the files

The seed line is a comment, so readers need to skip it:

```python
df = pd.read_csv("golden/600_short/in.csv", comment="#")     # pandas
```

```python
with open(path) as f:                                         # plain Python
    f.readline()        # "# seed: ..."
    f.readline()        # "data,sop,eop"
    data = [line.split(",")[0].strip() for line in f if line.strip()]
```

Any VHDL testbench or script that used to skip one header line now has to
skip two.

### How the seed works

One random generator is created per configuration from `--seed`, and the
frames are drawn from it one after another. Frames therefore differ from each
other, and the same seed with the same options always reproduces the same
files. Asking for more frames with the same seed keeps the earlier frames
unchanged, so `--frames 3` gives the first three frames of `--frames 5`.

Note that 150, 300 and 600 bps use the same matrix size, so for a given seed
their `in.csv` data bits are identical.

## Write and read order scripts (standalone)

`write_order.py` and `read_order.py` can be run on their own to check and look at
the interleaver order. Each one

1. checks that every cell of the 40 x `max_col` matrix is visited exactly once,
2. plots a heatmap where the colour of each cell is the step number at which it
   is written (or read).

You select the configuration with `--rate` and `--intl`, the same way as in
`gen_tv.py`. `max_col` is worked out from them (see the table below), so it is
never given by hand.

```
python write_order.py                                  # 150 bps short (18 columns)
python read_order.py --rate 1200 --intl long           # 288 columns, colour only
python read_order.py --rate 1200 --intl long --cols 0:18       # readable close-up
python write_order.py --rate 600 --intl long --save write.png  # no window, save a PNG
```

| Option | Default | Meaning |
|---|---|---|
| `--rate BPS` | `150` | One of `150 300 600 1200` |
| `--intl {short,long}` | `short` | Interleaver setting |
| `--cols START:END` | all | Plot only these matrix columns (`END` is exclusive, either side may be left out, e.g. `:18` or `270:`) |
| `--save FILE.png` | none | Save the figure instead of opening a window (use this on a machine without a display) |

### Reading the plot

- **Small views show the numbers.** When 18 columns or fewer are visible, the
  step number is printed inside every cell.
- **Large views are colour only.** With more than 18 columns the numbers would
  be unreadable, so only the colour is drawn. It still shows the pattern: the
  colour runs from dark (step 1) to yellow (last step).
- **Slice a wide matrix** with `--cols`, e.g. `--cols 0:18` shows the first 18
  columns of the 288-column matrix with all numbers. This also works with
  `--save`.
- **Zoom in the window.** In the interactive window, use the zoom tool on a wide
  plot: the numbers appear automatically as soon as 18 or fewer columns are in
  view, and disappear again when you zoom out.
- **Hover** over any cell to see its row, column and step number in the
  toolbar.

In your own code:

```python
from write_order import gen_write_order
from read_order import gen_read_order

rows, cols = gen_write_order(18)     # entry i = (row, col) where bit i is written
```

The two functions take `max_col` directly and do not depend on the modem
configuration; use `max_col_for(rate, intl)` from `intl_common.py` if you need
the value for a given bit rate and interleaver setting.

## Matrix size by configuration

| Rate | short `max_col` | long `max_col` |
|---|---|---|
| 150, 300, 600 | 18 | 144 |
| 1200 | 36 | 288 |
