"""Interleaver write (load) order.

The input bits are written into a 40 x max_col matrix. Within a column the row
advances by 9 (mod 40) per bit, which visits all 40 rows once; after 40 bits
the next column starts at row 0.

Import:   from write_order import gen_write_order
Run alone: python write_order.py [--rate 150] [--intl short] [--cols 0:18] [--save write.png]
"""
from intl_common import ROWS, view_order_main

ROW_STEP = 9


def gen_write_order(max_col):
    """Return (row_indices, col_indices); entry i is where input bit i is written."""
    n = ROWS * max_col
    row_indices = [0] * n
    col_indices = [0] * n
    row = col = 0

    for i in range(n):
        row_indices[i] = row
        col_indices[i] = col
        if (i + 1) % ROWS == 0:         # column full: move to the next one
            row = 0
            col += 1
        else:
            row = (row + ROW_STEP) % ROWS

    return row_indices, col_indices


if __name__ == "__main__":
    view_order_main("write", gen_write_order)
