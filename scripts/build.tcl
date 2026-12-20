set root   $::env(ROOT)
set top    $::env(TOP)

set_device -device_version $::env(GW_VER) $::env(DEVICE)

# Same file list the Makefile passes to yosys, so the flows can't drift
foreach f $::env(RTL) {
    add_file -type vhdl "$root/$f"
}

add_file -type cst "$root/$::env(CST)"
if {[file exists "$root/$::env(SDC)"]} {
    add_file -type sdc "$root/$::env(SDC)"
} else {
    puts "WARNING: no SDC found, timing will be unconstrained"
}

set_option -top_module $top
set_option -vhdl_std vhd1993
set_option -output_base_name $top

run all

