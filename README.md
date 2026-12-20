# MIL\_STD\_188\_110B HF modem Interleaver Design in VHDL

Board: Gowin Tang Nano 9k

## Motivation

In digital communication, errors are inavitable.  
Few types of erors are below:  

1) Random bit error

2) Burst error

e.t.c

Foward Error Correction (FEC) encoder and a dcoder is used to detect and correct the bit errors. But against the burst error the efficiency of FEC encoder is low.  
So, Interleaver is introduced in digital communication chain to mitigate the burst error.  

* After the FEC encoder interleaver do rearrange the data bits so that the consecutive data bits are apart.
* After deinterleaving the burst error caused by the channel would be scattered around the whole data block/frame.
* This scattered error can be effectively solved by FEC encoder

Types of interleaving techniques

1) Block interleaver

2) Convolusional interleaver

3) S-random interleaver

e.t.c

In this MIL\_STD\_188\_110B HF modem block interleaver was used with specific rearraching pattern, so block interleaving is focussed in this project.

## Functionality

The block interleaving method is used here.
And the interleaver has 0s, 0.6s, 4.8s interleaver settings.
Interleaver block size is based on this interleaver settings.

Two interleaver matrices are used, since from one interleaver, data can be fetched while other interleaver is in loading mode.
Currently only the following configureation is considered for this implementation.
bit rate - 150, 300, 600, 1200 bps
interleaver mode - short (0.6s), long (4.8s)

Interleaver block based on the configureation is following.

|   bit rate   | Long interleaver | Long interleaver | short interleaver | short interleaver |
|--------------|------------------|------------------|-------------------|-------------------|
|              | # of rows        | # of cols        | # of rows         | # of cols         |
|   1200       | 40               | 288              |   40              | 36                |
|   600        | 40               | 144              |   40              | 18                |
|   300        | 40               | 144              |   40              | 18                |
|   150        | 40               | 144              |   40              | 18                |

Note: 300 and 150 bit rates get the same block size as 600 since they use repeated coding. 300 has 1/4 coding rate and 150 has 1/8 coding rate while 600 (and 1200) has 1/2 coding rate.

## Architecture 
![Architecture of Interleaver](./docs/arc_interleaver.jpg)

## loading algorithm

--TODO: explain algo

* First stage(input stage) updates when both ready and valid are high
* Keeps valid low otherwise
* Every other stages updates on every active edge clk

## fetching algorithm

*python code for loading and fetching algorithm can be found in `tb/write_addr.py` and `tb/read_addr.py`

## Design decisions

* write pointer, and read pointers are considered as pointers to a fifo with data depth is 2.
* each pointer is 2 bit length since 1 bit is to point the address, and one extra to differentiate full and empty.
* The interleaver is empty when `write_pointer[1:0] = read_pointer[1:0]`
* The interleaver is full when `write_pointer[0] = read_pointer[0]` and `write_pointer[1] != read_pointer[1]`
* Interleaver is half full if `write_pointer[0] != read_pointer[0]` and `write_pointer[1] = read_pointer[1]`
* `write_pointer[0] != read_pointer[0]` and `write_pointer[1] != read_pointer[1]` is an invalid condition that should never occur
* TODO: SUMMARIZE ABOVE CONDITIONS IN A TABLE
* Config is sampled when whole interleaver is empty and the first sob is in.
* Bram memory is used with data width 1 bit.  
* See following ref that bram can be configured to 1bit: [amd_ref](https://docs.amd.com/r/en-US/ug573-ultrascale-memory-resources/Block-RAM-Summary)
* Interleaver matrices are stored into the BRAM as a single dimentioned array
* Address flattening happens columnwise to get use of the constant row count (40)

## Interface

avalon streaming is used as input and output
TODO: to be validated

* resetn, clk
* config - data rate (150, 300, 600, 1200 bps), interleaver mode(short, long)
* stream signals - rdreq, val, data, sob, eob

## Verification procedure


## Board simulation

Using open source tool chain

* Simulation    : ghdl + gtkwave
* Synthesize    : yosys 
* Place and Route   : NextPnR
* Bitstream generation : Apicula
* Programming the board : openFPGALoader

## First board Simulation is done on 11/11/2026 - Failed due to not enough memory resources

* Things working fine 
    - RAM recognized in intl and fifo at synth state

* BUG: PNR failed due to not enough memory resources
    - memory mapped to SSRAM instead of BSRAM
    - SSRAM is similar to LUTRAM in xilinx
    - SSRAM: 16 X 4
    - one interleaver memory has 40 X 288 (=11520) bits
    - SSRAM cannot configured to 1 bit width 
    - so one intl matrix needs 11520/16 = 720 SSRAMs
    - Also there are 2 fifo each 8 X 8 
    - Single fifo needs 2 SSRAM (parallel concatanation)
    - In total 1444 SSRAM inferred where only 270 exists

* Update:
    - Successfull inferred BRAM after updating synchronous read mode from asynchronous

* Other things to update this iteration
    - fsm state registered not detected as fsm registers since presence of initial values.

* Lessons
    - Blidly addin the flowin make doesn't help, do an interactive synthesize/pnr then add the flow to make; otherwise can't get to know what is happening inside.

## Error signals from top

* err_stat(5 downto 0):
    - `err_stat(0)`   : input fifo full (not handling back pressure so whenever fifo is full this err stat goes high)
    - `err_stat(1)`   : error in sob position
    - `err_stat(2)`   : error in eob position
    - `err_stat(5 downto 3)`  : reserved

## References

* [MIL-STD-188-110B baseband link level MatLab model](https://www.mathworks.com/help/comm/ug/defense-communications-us-mil-std-188-110b-baseband-link-level.html)
* [Lushay Labs - Tang Nano 9k series](https://www.mathworks.com/help/comm/ug/defense-communications-us-mil-std-188-110b-baseband-link-level.html)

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
