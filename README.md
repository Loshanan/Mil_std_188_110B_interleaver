# MIL-STD-188-110B HF Modem Block Interleaver in VHDL

A VHDL implementation of the block interleaver of the MIL-STD-188-110B HF modem, together with a complete verification flow:

- Python-generated **golden test vectors** (random data, reproducible from a seed),
- a self-checking **GHDL testbench** with a 32-case regression sweep,
- an **on-board test** that streams the same vectors to the FPGA over UART and compares the returned data with the golden output.

**Board:** Gowin Tang Nano 9K (GW1NR-9)
**Supported configurations:** bit rate 150 / 300 / 600 / 1200 bps, interleaver short (0.6 s) / long (4.8 s)

## Contents

- [Motivation](#motivation)
- [Functionality](#functionality)
- [Architecture](#architecture)
- [Design decisions](#design-decisions)
- [Interface](#interface)
- [Repository layout](#repository-layout)
- [Getting started](#getting-started)
- [Test vectors](#test-vectors)
- [Simulation and regression](#simulation-and-regression)
- [Synthesis and programming](#synthesis-and-programming)
- [Board test](#board-test)
- [Error signals](#error-signals)
- [Development notes](#development-notes)
- [Development workflow](#development-workflow)
- [References](#references)

## Motivation

In digital communication, bit errors are inevitable. Two common kinds are:

1. **Random bit errors**: isolated flipped bits.
2. **Burst errors**: many consecutive bits corrupted by a fade or an interference burst.

A Forward Error Correction (FEC) encoder/decoder detects and corrects bit errors, but it is much less effective against burst errors. An **interleaver** placed after the FEC encoder rearranges the bits so that bits that were neighbours are far apart on the channel. After de-interleaving at the receiver, a burst of channel errors is scattered across the whole block, and the FEC decoder can correct the scattered errors.

Common interleaving techniques are block, convolutional and S-random interleavers. The MIL-STD-188-110B HF modem uses a **block interleaver** with a specific rearrangement pattern, which is what this project implements.

## Functionality

The standard defines three interleaver settings: none (0 s), short (0.6 s) and long (4.8 s). This implementation supports **short** and **long**. The interleaver block size depends on the setting and on the bit rate:

| Bit rate | Short: rows × cols | Long: rows × cols | Bits per block (short / long) |
|---|---|---|---|
| 1200 bps | 40 × 36 | 40 × 288 | 1440 / 11520 |
| 600 bps | 40 × 18 | 40 × 144 | 720 / 5760 |
| 300 bps | 40 × 18 | 40 × 144 | 720 / 5760 |
| 150 bps | 40 × 18 | 40 × 144 | 720 / 5760 |

300 and 150 bps use the same block size as 600 bps because they use repeated coding: 300 bps has a 1/4 coding rate and 150 bps a 1/8 coding rate, while 600 and 1200 bps use 1/2.

An interleaver block is built from several FEC frames: **3** for the short setting and **24** for the long setting (so one FEC frame is 240 bits at 150 to 600 bps and 480 bits at 1200 bps).

Two interleaver matrices are used (ping-pong): while one is read out, the other is loaded.

## Architecture

![Architecture of write operation](./docs/arc_write.png)
![Architecture of read operation](./docs/arc_write.png)
![Simulation Setup](./docs/sim_setup.png)
![Board Setup](./docs/board_setup.png)

### Loading (write) order

Bits are written column by column. Inside a column the row advances by 9 (mod 40) per bit, which visits all 40 rows exactly once; after 40 bits the next column starts at row 0.

- The first (input) stage updates only when both `ready` and `valid` are high, and keeps `valid` low otherwise.
- All other stages update on every active clock edge.

![Loading order](./docs/wr_order.png)

### Fetching (read) order

Bits are read row by row. The row advances by 1 and the column moves by -17 (mod number of columns) per bit. After row 39 the read restarts at row 0 in a column one further than the previous restart column.

Both orders are implemented as small Python reference models (`gen_write_order`, `gen_read_order`) that are used to generate the golden vectors and can be run on their own to check and plot the order (see [Test vectors](#test-vectors)).

![Fetching order](./docs/rd_order.png)

## Design decisions

- Following is outdate and need update!!!.
- Each interleaver matrix is stored in the BRAM as a single-dimension array. Address flattening is done column-wise, to take advantage of the constant row count (40)

## Interface

Avalon streaming is used for both input and output.

- `resetn`, `clk`
- configuration: data rate (150, 300, 600, 1200 bps) and interleaver mode (short, long)
- stream signals: `rdreq`, `val`, `data`, start-of-block and end-of-block markers (`sop` / `eop` in the testbench and the test-vector files)

## Repository layout

```
.
├── Makefile                  simulation, regression, synthesis, board test
├── src/rtl/                  synthesisable VHDL: top level, interleaver core,
│                             FIFO, UART, UART <-> Avalon-ST bridge
├── tb/
│   ├── vhdl/                 testbench (tb_avst_pkg.vhd and the test bench entity)
│   └── vectors/golden/       golden vectors, committed:
│       └── <rate>_<intl>/        in.csv, out.csv   (e.g. 600_short)
├── board/                    on-board UART test (see "Board test")
│   ├── run.py  tx.py  rx.py  UART.py  constants.py
│   ├── compare.py            board log vs golden output
│   └── requirements.txt
├── docs/                     architecture figure
└── build/                    generated files, git-ignored:
                              logs, netlists, bitstreams, regression logs
```

The test-vector generator (`gen_tv.py`, `write_order.py`, `read_order.py`, `intl_common.py`, its own `README.md` and `requirements.txt`) is in **TODO: path of the generator folder**.

## Getting started

**Tools**

| Purpose | Tool |
|---|---|
| Simulation | GHDL, GTKWave |
| Synthesis | Yosys (with the GHDL plugin) |
| Place and route | nextpnr (Gowin / Apicula) |
| Bitstream | Apicula (`gowin_pack`) |
| Programming | openFPGALoader |
| Vendor flow (optional) | Gowin EDA command line tool `gw_sh` |
| Scripts | Python 3 |

**Python environment**

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r board/requirements.txt          # pyserial, numpy, pandas
pip install -r <generator folder>/requirements.txt    # numpy, pandas, matplotlib
```

`matplotlib` is only needed for the optional order plots. On Ubuntu the interactive plot window needs `sudo apt install python3-tk`; otherwise use `--save file.png`.

Run all commands **from the repository root**, except the test-vector generator commands in the next section, which are shown relative to the generator folder.

## Test vectors

The golden vectors are generated by `gen_tv.py` (commands in this section are run from the generator folder). For every bit rate and interleaver setting it writes the interleaver input and its expected output:

```
tb/vectors/golden/<rate>_<intl>/in.csv      interleaver input
tb/vectors/golden/<rate>_<intl>/out.csv     expected interleaver output
```

```
python gen_tv.py --seed 123456 --frames 5          # all 8 configurations
python gen_tv.py --seed 7 --frames 2 --rate 600 1200 --intl short
```

| Option | Default | Meaning |
|---|---|---|
| `--seed N` | `123456` | random seed for the data bits |
| `--frames N` | `5` | interleaver blocks per configuration |
| `--rate BPS ...` | all | subset of `150 300 600 1200` |
| `--intl {short,long} ...` | both | subset of interleaver settings |
| `--out-dir DIR` | `golden/` next to the generator folder (`<generator folder>/../golden`) | output root |

**File format.** Both files start with the seed, then a header, then one row per bit:

```
# seed: 123456
data,sop,eop
0,1,0
1,0,0
...
```

In `in.csv`, `sop` / `eop` mark each FEC frame. In `out.csv` there is one `sop` and one `eop` per interleaver block. Every reader (testbench, `tx.py`, `compare.py`) skips the seed line.

**Seeds.** One random generator is created per configuration from `--seed` and the frames are drawn from it in order. The same seed and frame count always give identical files, and asking for more frames keeps the earlier ones unchanged. Regenerating the vectors rewrites every file, so commit a regeneration on its own and name the seed in the commit message.

**Order scripts.** `write_order.py` and `read_order.py` can be run on their own to check that every matrix cell is visited exactly once, and to plot the order as a heatmap:

```
python write_order.py --rate 600 --intl short
python read_order.py --rate 1200 --intl long --cols 0:18     # readable close-up
python read_order.py --rate 1200 --intl long --save read.png
```

Step numbers are printed inside the cells when 18 or fewer columns are visible. In the interactive window, zooming in shows them, and hovering a cell shows its row, column and step.

## Simulation and regression

The testbench (`tb/vhdl/tb_avst_pkg.vhd`) drives the design with `in.csv` and checks the output against `out.csv`. Random `valid` gaps and random `ready` can be switched on (`RAND_VALID`, `RAND_READY`):

- `drive_avst` reads `in.csv` and drives the Avalon-ST input.
- `monitor_avst` compares every output beat with `out.csv` and writes the output to a log in the same `data,sop,eop` format.
- `compare_log_files` compares that log against `out.csv` again and prints the final line `PASS: Log file matches reference file.` or `FAIL: N mismatches found.`
- Mismatch reporting is capped (`max_reports`, default 10 per procedure) so a failing run does not flood the log. A summary line gives the total number of rows compared and mismatches.

**One case**

```
make sim BITRATE=600 INTL=long RAND_READY=false RAND_VALID=true
```

**Regression.** `make regression` runs every combination of bit rate, interleaver setting, random ready (off/on) and random valid (off/on): 4 × 2 × 2 × 2 = **32 cases**. Each case is run as its own `make sim`, its output goes to `build/regress_logs/<case>.log`, and the console shows one status table:

```
bitrate  intl   ready=off  ready=off  ready=on   ready=on
                valid=off  valid=on   valid=off  valid=on
-------------------------------------------------------------
150      short  PASS       PASS       PASS       PASS
...
Regression: 32 / 32 passed
```

A case counts as passed only if the simulation exits with code 0 **and** its log contains the `PASS: Log file matches reference file` line. The target exits non-zero if any case fails, and the summary lists the failed cases with the path of their logs.

## Synthesis and programming

Open-source flow: GHDL → Yosys → nextpnr → Apicula → openFPGALoader.

Vendor flow (optional): Gowin EDA command line tool `gw_sh`, driven by a Tcl script.

The bitstream is only valid for the configuration (bit rate and interleaver mode) it was built for. Name outputs per configuration, so the board test never uses a bitstream from a different one.

## Board test

The board test streams the golden input to the FPGA over UART, receives the interleaved output, and compares it with the golden output. Only the **data bit stream** crosses the UART; the start/end-of-block markers are generated and checked on the board itself (see [Error signals](#error-signals)).

**Run**

```
make board-test PORT=/dev/ttyUSB1 BAUD=115200 BR=150 INTL=short     # run + compare
make board-compare BR=150 INTL=short                                # compare the last log again
```

The scripts can also be used directly (always from the repository root):

```
python board/run.py both --port /dev/ttyUSB1 --bitrate 150 --intl short    # modes: tx | rx | both
python board/compare.py --bitrate 150 --intl short
```

Defaults for the port, baud rate, bit rate, interleaver mode, folders and the receive idle timeout are in `board/constants.py`.

**How it works**

- `tx.py` reads `in.csv`, takes the `data` column and packs every 8 bits into one byte (first row = least significant bit). `UART.send` writes the bytes in chunks of 16 with a short pause, so the receiver FIFO does not overflow.
- `rx.py` receives the returned bytes (in `both` mode `run.py` starts it in a thread before the transmission), unpacks each byte back to 8 one-bit rows in the same order, and writes the log `build/board_logs/bd_<intl>_<rate>.csv`. It stops after the expected number of bytes plus a short grace period (to catch extra bytes), or after an idle timeout.
- `compare.py` takes the `data` column of `out.csv` and compares it with the log bit by bit. The `sop` column is only used to find frame boundaries for the report.

**Result**

`compare.py` prints `PASS` or `FAIL` and exits with 0 (pass), 1 (mismatch) or 2 (a file is missing or malformed), so `make` stops on a failure. On a failure the report shows the length difference, the number of mismatching bits, the mismatch count per frame, and the first mismatches with bit index, frame, position in the frame, byte and bit-in-byte, and expected and received values.

| What you see | Likely cause |
|---|---|
| a few mismatches at the same positions in every frame | a real logic or addressing error |
| missing bytes, then mismatches from one byte onwards | a dropped byte (UART overflow, pacing too fast) |
| extra bytes with no content mismatches | the board sent more than the block |
| mismatch rate near 50 % | wrong configuration (bitstream built for a different bit rate or interleaver mode), or stale golden data |

Python requirements for the board scripts are in `board/requirements.txt`.

## Error signals

`err_stat(5 downto 0)` from the top level:

| Bit | Meaning |
|---|---|
| `err_stat(0)` | input FIFO full (back pressure is not handled, so this goes high whenever the FIFO is full) |
| `err_stat(1)` | error in start-of-block position |
| `err_stat(2)` | error in end-of-block position |
| `err_stat(5 downto 3)` | reserved |

## Development notes

**First board test (2026-11-11): failed, not enough memory resources.**

- What worked: the RAM was recognised in the interleaver and the FIFO at the synthesis stage.
- Bug: place and route failed because the memory was mapped to SSRAM instead of BSRAM.
  - SSRAM is like LUTRAM in Xilinx devices. It is 16 × 4 and cannot be configured to 1-bit width.
  - One interleaver matrix has 40 × 288 = 11520 bits, so it needs 11520 / 16 = 720 SSRAMs.
  - Each of the 2 FIFOs (8 × 8) needs 2 SSRAMs in parallel.
  - In total 2 × 720 + 2 × 2 = 1444 SSRAMs were inferred, where only 270 exist.
- Fix: BRAM was inferred successfully after changing the memory from asynchronous to synchronous read.
- Also to update: the FSM state register was not detected as an FSM because of its initial values.

**Lessons**

- Adding a flow to `make` blindly does not help. Do an interactive synthesis and place-and-route first, then put it into the Makefile, otherwise you cannot see what happens inside.
- A UART receiver FIFO overflows if the transmitter sends in one burst, so the sender is paced (chunks of 16 bytes with a pause).
- A simulation can print errors and still exit with code 0, so the regression decides pass or fail from the exit code and the `PASS` line together.

## Development workflow

- Keep `main` working. Make changes on short branches, and merge when `make regression` passes (plus `make board-test` for changes to the RTL or the board scripts).
- Commit messages follow `area: what changed`.
- Releases are tagged `vMAJOR.MINOR.PATCH` with an annotated tag (`git tag -a v1.1.0 -m "..."`) on a passing `main`. The tag message lists the configurations that passed on the board and the tool versions. Push with `git push --follow-tags origin main`.
- Build outputs live in `build/` and are not committed. The golden vectors are committed.

## References

- [MIL-STD-188-110B baseband link level MATLAB model](https://www.mathworks.com/help/comm/ug/defense-communications-us-mil-std-188-110b-baseband-link-level.html)
- [Lushay Labs: Tang Nano 9K series](https://learn.lushaylabs.com/tang-nano-series/)
- [AMD UG573: block RAM summary](https://docs.amd.com/r/en-US/ug573-ultrascale-memory-resources/Block-RAM-Summary)


<!-- 

### Time logging
---------------
Started project on 03/Sep/2026  
03/Sep/2026 - Started Readme.md (~ 1hour)  
04/Sep/2026 - Continued Readme.md - refreshing the idea about funcitonality and making ready to start design work (~ 1hour)  
06/Sep/2026 - Architecture design start (write) (~ 0.5 hour)  
07/Sep/2026 - Architecture design (write) (~0.5 hour)  
09/Sep/2026 - Architecture design (write) (~ 1hour)  
10/Sep/2026 - Architecture design (write) (~ 0.5 hour)  
11/Sep/2026 - Architecture design (read) (~ 1.5 hour)  
13/Sep/2026 - Coding Done for write logic (~ 3 hour)  
14/Sep/2026 - Coding for read logic (~ 1 hour)  
16/Sep/2026 - Coding for read logic (~ 1.5 hour)  
17/Sep/2026 - Finish reading logic and started coding the mem (~ 1 hour)  
18/Sep/2026 - Finished coding mem and started tv gen script py (~1.5 hour)  
20/Sep/2026 - Started with ghdl, and gtkwave for simualtion (~1 hour)  
22/Sep/2026 - Test vector generation script in python (~1.5 hour)  
23/Sep/2026 - Researching about a testing environment (~1 hour)  
29/Sep/2026 - Started debugging waveform with gtkwave (~1 hour)  
02/Oct/2026 - single frame passing, debugging multi frames (~1.5 hour) 
03/Oct/2026 - Multi frame passing, debugging long interleaver mode (~3 hour)
04/Oct/2026 - Finished debugging, git init, more to test (~2 hour)
05/Oct/2026 - Started debugging system with back pressure (~1.5 hour)
06/Oct/2026 - Fixed error in back pressure (~1.5 hour)
07/Oct/2026 - Trying to add file comparison in vhdl tb itself (~2 hour)
              (Bug - while reading ref file readline reads only one char; happens in the middle of the run)
08/Oct/2026 - Fixed realine bug - problem: trying to compare without closing the logging file then opening the same log file in read mode for comparison
              Added random valid - needs further testing like regression
              (~2 hour)
08/Oct/2026 - all regressions generated - working fine (need to check the idle out clock period)
              (~1.5 hour)
09/Oct/2026 - all simulation done; regression is passing for all (~1 hour)
13/Oct/2026 - tried to install ghdl-yosys-plugin: failed (~1 hour)
              (Decided to run the design in tang nano 9k; First thing is to familiarize with the board)
14/Oct/2026 - Getting familiarize with this Tang Nano 9k board (~1 hour)
15/Oct/2026 - Getting familiarize with open source tool chain (~1 hour)
16/Oct/2026 - Loaded first LED lighting bitstream to fpga - fpga working well (~1.5 hour)
17/Oct/2026 - Getting familarize with fpga
18/Oct/2026 - Getting familarize with fpga
19/Oct/2026 - Started uart module (~1.5 hour)
21/Oct/2026 - Playing with fpga uart (~1 hour)
22/Oct/2026 - Done uart rx module and working in board (~1 hour)
23/Oct/2026 - wrote uart tx module (~ 1.5 hour)
26/Oct/2026 - working on developing fifo for board setup (~1.5 hour)
28/Oct/2026 - working on developing fifo for board setup (~1.5 hour)
29/Oct/2026 - finished fifo simulation (~1.5 hour)
03/Nov/2026 - uart avlnst bridge skeleton (~1.5 hour) : focus only 5% : PLEASE TRIAIN YOUR MIND TO FOCUS : this current approach is so inneffective.
04/Nov/2026 - uart bridge receiving uart adn converting to avlnst - next need to verify bit to bit (~1.5 hour)
05/Nov/2026 - avalon stream to uart developed - need testing (~1 hour) - not enough focus
10/Nov/2026 - top moduel synthesized; todo python test to board
11/Nov/2026 - created python test; Not enough resources in board to run full setup :-((   (~1.5 hour)
12/Nov/2026 - ran test on board, output length is 1/3 of input; need debug (see first board simulation results for last days bug) (~1.5 hour)
13/Nov/2026 - trying to debug design in board; everytime it runs it gives different values; (Interleaver was in half filled state-> so each run different results; reset before every run) (spent around 2 hours to find this reset thing)
14/Nov/2026 - Saturday worked on full day found sob mismatch while giving, now only 6 bit mismatching in board run; need debug
16/Nov/2026 - bit flip happens in interleaver (~ 1.5 hour)
17/Nov/2026 - debug in few bits board run (~1.5 hour)
29/Nov/2026 - after working for few days found issue : big memory causing unexpected errors eventhough timing was pass in nextpnr.
03/Dev/2026 - synthesized in gowin ide and design works fine in board. need resource optimize, clean (~1.5 hour)
08/Dev/2026 - 150 long success in board (~ 1.5 hour)
16/Dec/2026 - all configs pass in board
-->

<!--
TODO:
DONE-------------------------------------------- *) end simulation
DONE-------------------------------------------- *) tb output comparison
DONE-------------------------------------------- *) toggle input valid
DONE-------------------------------------------- *) Simulate all at once (like regression)
DONE-------------------------------------------- *) Generate all test vectors with defined seed
DONE-------------------------------------------- *) Stress test on fifo
DONE-------------------------------------------- *) uart bridge in test
DONE-------------------------------------------- *) uart bridge out test
DONE-------------------------------------------- *) add pass count to regression
DONE-------------------------------------------- *) board setup
DONE-------------------------------------------- *) Synth, Route
DONE-------------------------------------------- *) python test to run on board
DONE-------------------------------------------- *) test for all waveforms with larger data size
DONE-------------------------------------------- *) find reason for difference between nextpnr and gowin - nextpnr don't know 
                                                    that this perticular BSRAM cannot be configured to 1 or 2 bit
DONE-------------------------------------------- *) resource opt     -- 4 BSRAM instead of 1 since GW1NR-9C doesn't support 1 bit 
                                                    width memory - Bad design decision
DONE-------------------------------------------- *) easify the board test 
DONE-------------------------------------------- *) automate synth tcl flow
DONE-------------------------------------------- *) directory structure and make file
DONE-------------------------------------------- *) check board test requirements
DONE-------------------------------------------- *) fix file path issue in board test make flow vs python
DONE-------------------------------------------- *) board test compare logs
DONE-------------------------------------------- *) gen vectors with seed at top in file - add readme, gen for all or one
DONE-------------------------------------------- *) add read and write order plots to doc
DONE-------------------------------------------- *) clean makefile
DONE-------------------------------------------- *) verify all make options
DONE-------------------------------------------- *) add config as generic top
2) Make it synchrounous reset for the core
   clean code
3) update memory to 4 bit data width
4) clean 
*) Documentation and finish
*) push and CV update

Problems:
*) make oss dont' know about what config is build for, it says no chagnes to be done even if we want to run for another intl config
*) make gowin don't accept generics in sh, so need to manually edit the top file to change intl config

TODO:
*) make the uart baud rate configureable from outside
-->
