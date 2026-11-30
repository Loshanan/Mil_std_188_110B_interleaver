GHDL	:= ghdl
GTKWAVE	:= gtkwave

BOARD=tangnano9k
FAMILY=GW1N-9C
DEVICE=GW1NR-LV9QN88PC6/I5

STD			:= 08
SIM_TIME	?= 30us
IDLE_CLKS	?= 50000		# longest matrix 1200 long, takes 40X188=11520 clk cycles to steadily write, with ~3clk delay we need X4 clocks to be idle (46080)

BR			?= 150
INTL		?= short
RAND_READY	?= true
RAND_VALID	?= true
GENERICS  	:= -gg_bit_rate=$(BR) -gg_intl_mode=$(INTL) -gg_idle_clks=$(IDLE_CLKS) -gg_rand_ready=$(RAND_READY) -gg_rand_valid=$(RAND_VALID)

WORK_DIR	:= work_dir
SRC_DIR		:= src/rtl
TB_DIR		:= tb
LOG_DIR		:= $(TB_DIR)/sim_logs

TOP			:= top
TOP_RTL		:= $(SRC_DIR)/top.vhd
TOP_TB 		:= tb_hf_mod_interleaver
TOP_TB_BRIDGE	:= tb_uart_avlnst_bridge
TOP_TB_BOARD 	:= tb_top

SDC			:= src/sdc/tangnano9k.cst

RTL_CORE	:= $(SRC_DIR)/core/hf_mod_interleaver.vhd
RTL_BRIDGE	:= $(SRC_DIR)/uart/uart_trx.vhd \
			   $(SRC_DIR)/fifo/fifo_sync.vhd \
			   $(SRC_DIR)/bridge/uart_avlnst_bridge.vhd

TB			:= $(TB_DIR)/tb_avalon_st_driver_pkg.vhd \
			 	$(TB_DIR)/tb_hf_mod_interleaver.vhd
TB_BRIDGE	:= $(TB_DIR)/tb_uart_avlnst_bridge.vhd
TB_BOARD	:= $(TB_DIR)/tb_top.vhd


WAVE		:= $(LOG_DIR)/wave.ghw
WAVE_CFG	:= $(TB_DIR)/wave_config.gtkw

.PHONY: all regression sim wave sim_bridge wave_bridge clean

all : $(TOP).fs

regression:
		@for br in 150 300 600 1200; do \
				for intl in short long; do \
						echo "=================================";\
						echo "BR=$$br INTL=$$intl";\
						echo "=================================";\
						for rr in false true; do \
								for rv in false true; do \
										echo "Random ready = $$rr; Random valid = $$rv"; \
										$(MAKE) -s sim \
												BR=$$br	\
												INTL=$$intl \
												RAND_READY=$$rr \
												RAND_VALID=$$rv || exit 1; \
								done \
						done \
				done \
		done
sim: 
		mkdir -p $(WORK_DIR)
		$(GHDL) -a --workdir=$(WORK_DIR) $(RTL_CORE) $(TB)
		$(GHDL) -e --workdir=$(WORK_DIR) $(TOP_TB)
		$(GHDL) -r --workdir=$(WORK_DIR) $(TOP_TB) $(GENERICS) --wave=$(WAVE)

wave:
		$(GTKWAVE) $(WAVE) $(WAVE_CFG)

sim_bridge: $(RTL_BRIDGE) $(TB_BRIDGE)
	mkdir -p $(WORK_DIR)
	$(GHDL) -a --std=08 --workdir=$(WORK_DIR) $(RTL_BRIDGE) $(TB_BRIDGE)
	$(GHDL) -e --std=08 --workdir=$(WORK_DIR) $(TOP_TB_BRIDGE)
	$(GHDL) -r --std=08 --workdir=$(WORK_DIR) $(TOP_TB_BRIDGE) --wave=$(LOG_DIR)/bridge.ghw

wave_bridge: $(LOG_DIR)/bridge.ghw
	$(GTKWAVE) $< $(TB_DIR)/bridge_config.gtkw

sim_top: $(RTL_BRIDGE) $(TB_BOARD)
	mkdir -p $(WORK_DIR)
	$(GHDL) -a --std=08 --workdir=$(WORK_DIR) $(RTL_CORE) $(RTL_BRIDGE) $(TOP_RTL) $(TB_BOARD)
	$(GHDL) -e --std=08 --workdir=$(WORK_DIR) $(TOP_TB_BOARD)
	$(GHDL) -r --std=08 --workdir=$(WORK_DIR) $(TOP_TB_BOARD) --wave=$(LOG_DIR)/top.ghw --stop-time=200ms

wave_top: $(LOG_DIR)/top.ghw
	$(GTKWAVE) $< $(TB_DIR)/wave_top.gtkw
	
$(TOP).json: $(RTL_CORE) $(RTL_BRIDGE) $(TOP_RTL)
	yosys -m ghdl -p "ghdl --std=$(STD) $^ -e $(TOP); synth_gowin -top $(TOP) -json $@"

$(TOP)_pnr.json: $(TOP).json $(SDC)
	nextpnr-himbaechel --json $< --freq 27 --write $@ --device $(DEVICE) --vopt family=$(FAMILY) --vopt cst=$(SDC) --report pnr_report.json

$(TOP).fs: $(TOP)_pnr.json
	/mnt/work/projects/.tangnano9k/bin/gowin_pack -d $(FAMILY) -o $@ $<

load: $(TOP).fs
	openFPGALoader -b $(BOARD) $<

clean:
	rm -rf $(WORK_DIR) $(LOG_DIR)/* $(TOP).fs ./test/__pycache__

.PHONY: all regression sim wave sim_bridge wave_bridge load clean
.INTERMEDIATE: $(TOP).json $(TOP)_pnr.json
