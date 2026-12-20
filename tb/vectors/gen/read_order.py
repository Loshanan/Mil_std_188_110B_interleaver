"""Interleaver read (fetch) order.

Bits are read out row by row: the row advances by 1 and the column moves by
-17 (mod max_col) per bit. After row 39 the read restarts at row 0 in a column
one further than the previous restart column.

Import:   from read_order import gen_read_order
Run alone: python read_order.py [--rate 150] [--intl short] [--cols 0:18] [--save read.png]
"""
from intl_common import ROWS, view_order_main

COL_STEP = 17


def gen_read_order(max_col):
    """Return (row_indices, col_indices); entry i is where output bit i is read."""
    n = ROWS * max_col
    row_indices = [0] * n
    col_indices = [0] * n
    row = col = 0
    restart_col = 0                     # column used when the row wraps to 0

    for i in range(n):
        row_indices[i] = row
        col_indices[i] = col
        if row == ROWS - 1:             # last row: restart from row 0
            row = 0
            restart_col += 1
            col = restart_col
        else:
            row += 1
            col = (col - COL_STEP) % max_col

    return row_indices, col_indices


if __name__ == "__main__":
    view_order_main("read", gen_read_order)
