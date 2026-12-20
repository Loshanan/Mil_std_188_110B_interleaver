"""Compare a board log against the golden interleaver output.

The board sends back only the data bit stream (sop/eop are checked on the
board itself), so only the `data` column of the golden out.csv is compared.
The golden file is read as it is: a "# ..." first line is skipped, and its sop
column is used only to find frame boundaries for the report.

Exit code: 0 = PASS, 1 = FAIL (mismatch), 2 = could not compare (file missing
or malformed).

    python board/compare.py --bitrate 600 --intl short
    python board/compare.py --ref tb/vectors/golden/600_short/out.csv --log some_old_log.csv
"""
import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

import constants


class CompareError(Exception):
    """A file is missing or not in the expected format."""


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def _read_csv(path, what):
    path = Path(path)
    if not path.is_file():
        raise CompareError(f"{what} not found: {path}")
    try:
        return pd.read_csv(path, comment="#")
    except pd.errors.EmptyDataError:        # zero-byte file
        return pd.DataFrame()


def _bit_column(df, column, what):
    if column not in df.columns:
        raise CompareError(f"{what}: no '{column}' column (found {list(df.columns)})")
    values = pd.to_numeric(df[column], errors="coerce")
    if values.isna().any() or not values.isin([0, 1]).all():
        raise CompareError(f"{what}: column '{column}' must contain only 0 and 1")
    return values.to_numpy(dtype=np.int64)


def load_ref(path):
    """Return (data, sop) bit arrays from a golden out.csv."""
    df = _read_csv(path, "reference file")
    data = _bit_column(df, "data", "reference file")
    if len(data) == 0:
        raise CompareError(f"reference file has no data rows: {path}")
    if "sop" in df.columns:
        sop = _bit_column(df, "sop", "reference file")
    else:
        sop = np.zeros_like(data)
    return data, sop


def load_log(path):
    """Return the data bits of a board log (header 'data', one bit per line)."""
    df = _read_csv(path, "board log")
    if df.columns.empty:                    # zero-byte file: nothing received
        return np.zeros(0, dtype=np.int64)
    return _bit_column(df, "data", "board log")


# --------------------------------------------------------------------------
# Comparison
# --------------------------------------------------------------------------
@dataclass
class Result:
    ref: np.ndarray             # expected data bits
    board: np.ndarray           # received data bits
    bad: np.ndarray             # indices of differing bits (within the overlap)
    starts: np.ndarray          # index of the first bit of each reference frame

    @property
    def compared(self):
        return min(len(self.ref), len(self.board))

    @property
    def passed(self):
        return len(self.ref) == len(self.board) and len(self.bad) == 0


def frame_starts(sop):
    starts = np.flatnonzero(sop)
    if len(starts) == 0 or starts[0] != 0:
        starts = np.insert(starts, 0, 0)
    return starts


def compare_bits(ref, sop, board):
    n = min(len(ref), len(board))
    bad = np.flatnonzero(ref[:n] != board[:n])
    return Result(ref, board, bad, frame_starts(sop))


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------
def format_report(res, label, max_show=10):
    n_ref, n_board = len(res.ref), len(res.board)
    n_frames = len(res.starts)

    if res.passed:
        return (f"PASS  {label}: all {n_ref} bits match "
                f"({n_frames} frame(s), 0 mismatches)")

    out = [f"FAIL  {label}"]

    # length
    diff = n_board - n_ref
    if diff == 0:
        out.append(f"  length  : {n_board} bits, as expected")
    else:
        word = "extra" if diff > 0 else "missing"
        out.append(f"  length  : {n_board} bits received, {n_ref} expected "
                   f"({abs(diff)} bit(s) = {abs(diff) / 8:g} byte(s) {word})")
    if n_board % 8:
        out.append("  warning : the log is not a whole number of bytes")

    # content (over the part both streams have)
    n, k = res.compared, len(res.bad)
    rate = k / n if n else 0.0
    out.append(f"  content : {k} mismatching bit(s) out of {n} compared "
               f"({100 * rate:.2f}%)")

    if k:
        frame_of = np.searchsorted(res.starts, res.bad, side="right") - 1
        counts = np.bincount(frame_of, minlength=n_frames)
        hit = np.flatnonzero(counts)
        listed = ", ".join(f"{f}: {counts[f]}" for f in hit[:20])
        more = f", ... (+{len(hit) - 20} more)" if len(hit) > 20 else ""
        out.append(f"  frames  : {len(hit)} of {n_frames} with mismatches "
                   f"[frame: count]  {listed}{more}")

        out.append("")
        out.append(f"  first {min(k, max_show)} mismatch(es):")
        out.append("       bit  frame  pos_in_frame  byte  bit_in_byte  expected  got")
        for i, fr in zip(res.bad[:max_show], frame_of[:max_show]):
            out.append(f"  {i:8d}  {fr:5d}  {i - res.starts[fr]:12d}  {i // 8:4d}  "
                       f"{i % 8:11d}  {res.ref[i]:8d}  {res.board[i]:3d}")
        if k > max_show:
            out.append(f"  ... {k - max_show} more not shown (see --max-show)")
        out.append("  (bit_in_byte 0 = first bit received = LSB)")

        if n >= 64 and rate >= 0.4:
            out.append("  NOTE    : a mismatch rate near 50% ")

    return "\n".join(out)


def compare_files(ref_path, log_path, label="", max_show=10):
    """Print the report and return True on PASS.

    Raises CompareError if a file is missing or malformed.
    """
    ref, sop = load_ref(ref_path)
    board = load_log(log_path)
    res = compare_bits(ref, sop, board)
    print(format_report(res, label or Path(log_path).stem, max_show))
    return res.passed


# --------------------------------------------------------------------------
# Command line (run from the repo root)
# --------------------------------------------------------------------------
def ref_file(bitrate, intl):
    return f"{constants.golden_dir}/{bitrate}_{intl}/out.csv"


def log_file(bitrate, intl):
    return f"{constants.log_dir}/bd_{intl}_{bitrate}.csv"      # the name rx.py writes


def parse_args():
    ap = argparse.ArgumentParser(
        description="Compare the board log with the golden interleaver output.")
    ap.add_argument("--bitrate", type=int, default=constants.bitrate)
    ap.add_argument("--intl", default=constants.intlsetting)
    ap.add_argument("--ref", help="reference file (default: "
                    f"{constants.golden_dir}/<bitrate>_<intl>/out.csv)")
    ap.add_argument("--log", help="board log file (default: "
                    f"{constants.log_dir}/bd_<intl>_<bitrate>.csv)")
    ap.add_argument("--max-show", type=int, default=10,
                    help="mismatches to list (default: 10)")
    return ap.parse_args()


def main():
    args = parse_args()
    ref_path = args.ref or ref_file(args.bitrate, args.intl)
    log_path = args.log or log_file(args.bitrate, args.intl)
    label = f"{args.bitrate}_{args.intl}"
    try:
        ok = compare_files(ref_path, log_path, label, args.max_show)
    except CompareError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
