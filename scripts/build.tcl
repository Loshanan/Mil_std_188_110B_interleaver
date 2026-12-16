# root directory
set root /mnt/work/projects/hf_mod_interleaver/

# set device
set_device -device_version C GW1NR-LV9QN88PC6/I5 

# source files
add_file -type vhdl $root/src/rtl/fifo/fifo_sync.vhd
add_file -type vhdl $root/src/rtl/uart/uart_trx.vhd
add_file -type vhdl $root/src/rtl/bridge/uart_avlnst_bridge.vhd
add_file -type vhdl $root/src/rtl/core/hf_mod_interleaver.vhd
add_file -type vhdl $root/src/rtl/top.vhd

# constraints
add_file -type cst $root/src/sdc/tangnano9k.cst
add_file -type sdc $root/src/sdc/clock.sdc

# options
set_option -top_module top
set_option -vhdl_std vhd1993
set_option -output_base_name top

# synth and impl
run all


