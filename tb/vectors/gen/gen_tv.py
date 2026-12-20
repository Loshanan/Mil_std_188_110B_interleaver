"""Generate golden test vectors for the interleaver.

For every (bit rate, interleaver setting) pair it writes

    <out-dir>/<rate>_<intl>/in.csv     interleaver input  (data, sop, eop)
    <out-dir>/<rate>_<intl>/out.csv    interleaver output (data, sop, eop)

Each file starts with a line "# seed: <seed>" followed by the CSV header.

Examples:
    python gen_tv.py --seed 123456 --frames 5
    python gen_tv.py --seed 7 --frames 2 --rate 600 1200 --intl short
"""
import argparse
import itertools
from pathlib import Path

import numpy as np
import pandas as pd

from intl_common import (INTL_MODES, RATES, ROWS, check_order,
                         input_frames_per_output, max_col_for)
from read_order import gen_read_order
from write_order import gen_write_order

DEFAULT_OUT_DIR = Path(__file__).resolve().parent.parent / "golden"
COLUMNS = ["data", "sop", "eop"]


def gen_frames(rate, intl, n_frames, seed):
    """Return (input_frames, output_frames), each a list of (N, 3) int arrays.

    One generator is seeded once and the frames are drawn from it in order, so
    the same seed and frame count always give the same vectors.
    """
    max_col = max_col_for(rate, intl)
    frame_size = ROWS * max_col
    fec_len = frame_size // input_frames_per_output(intl)   # FEC frame length

    write_rows, write_cols = gen_write_order(max_col)
    read_rows, read_cols = gen_read_order(max_col)
    check_order(write_rows, write_cols, max_col, name="write order")
    check_order(read_rows, read_cols, max_col, name="read order")

    rng = np.random.default_rng(seed)
    input_frames, output_frames = [], []

    for _ in range(n_frames):
        bits = rng.integers(0, 2, frame_size)

        # input frame: data + sop/eop marking each FEC frame
        frame_in = np.zeros((frame_size, 3), dtype=int)
        frame_in[:, 0] = bits
        frame_in[::fec_len, 1] = 1
        frame_in[fec_len - 1::fec_len, 2] = 1

        # interleave: write in write order, read in read order
        matrix = np.zeros((ROWS, max_col), dtype=int)
        matrix[write_rows, write_cols] = bits
        frame_out = np.zeros((frame_size, 3), dtype=int)
        frame_out[:, 0] = matrix[read_rows, read_cols]
        frame_out[0, 1] = 1             # one sop/eop per interleaver frame
        frame_out[-1, 2] = 1

        input_frames.append(frame_in)
        output_frames.append(frame_out)

    return input_frames, output_frames


def write_csv(path, frames, seed):
    """Write frames to path, with the seed on the first line."""
    table = pd.DataFrame(np.vstack(frames), columns=COLUMNS)
    with open(path, "w", newline="") as f:
        f.write(f"# seed: {seed}\n")
        table.to_csv(f, index=False)


def save_frames(config_dir, input_frames, output_frames, seed):
    config_dir.mkdir(parents=True, exist_ok=True)
    write_csv(config_dir / "in.csv", input_frames, seed)
    write_csv(config_dir / "out.csv", output_frames, seed)


def positive_int(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return value


def parse_args():
    ap = argparse.ArgumentParser(
        description="Generate interleaver golden test vectors.")
    ap.add_argument("--seed", type=int, default=123456,
                    help="random seed (default: 123456)")
    ap.add_argument("--frames", type=positive_int, default=5,
                    help="interleaver frames per configuration (default: 5)")
    ap.add_argument("--rate", type=int, nargs="+", choices=RATES, default=RATES,
                    metavar="BPS", help=f"bit rates to generate, from {RATES} "
                                        "(default: all)")
    ap.add_argument("--intl", nargs="+", choices=INTL_MODES, default=INTL_MODES,
                    help="interleaver settings to generate (default: both)")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR,
                    help=f"output root (default: {DEFAULT_OUT_DIR})")
    return ap.parse_args()


def main():
    args = parse_args()
    for rate, intl in itertools.product(args.rate, args.intl):
        input_frames, output_frames = gen_frames(rate, intl, args.frames, args.seed)
        config_dir = args.out_dir / f"{rate}_{intl}"
        save_frames(config_dir, input_frames, output_frames, args.seed)
        print(f"{rate}_{intl}: {args.frames} frame(s) x "
              f"{len(input_frames[0])} bits -> {config_dir}")
    print(f"Seed used: {args.seed}")


if __name__ == "__main__":
    main()

