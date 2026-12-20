# =====================================================================
# Configuration
# =====================================================================
-include local.mk

GHDL		?= ghdl
GTKWAVE		?= gtkwave
GOWIN_PACK	?= gowin_pack
GW_SH		?= gw_sh

BOARD	:= tangnano9k
FAMILY	:= GW1N-9C
DEVICE	:= GW1NR-LV9QN88PC6/I5
GW_PART	:= GW1NR-9C
GW_VER	:= C

STD			:= 08
SIM_TIME	?= 30us

# Longest matrix is 1200; ~40x188 = 11520 clks to write steadily, with ~3 clk
# delay we need x4 idle clocks (46080).
IDLE_CLKS	?= 50000
BITRATE		?= 150
INTL		?= short
RAND_READY	?= true
RAND_VALID	?= true

# =====================================================================
# Paths and sources
# =====================================================================
SRC_DIR		:= src/rtl
TB_DIR		:= tb
BUILD		:= build
SIM_DIR		:= $(BUILD)/sim
OSS_DIR 	:= $(BUILD)/oss
GW_DIR		:= $(BUILD)/gowin
GOLDEN		:= $(TB_DIR)/vectors/golden
BOARD_LOGS	:= $(BUILD)/board_logs

TB_CORE		:= $(TB_DIR)/vhdl/tb_avst_pkg.vhd $(TB_DIR)/vhdl/tb_interleaver.vhd
TB_BITRATEIDGE	:= $(TB_DIR)/vhdl/tb_uart_bridge.vhd
TB_BOARD	:= $(TB_DIR)/vhdl/tb_board.vhd

TB_CORE_TOP		:= tb_interleaver
TB_BITRATEIDGE_TOP	:= tb_uart_bridge
TB_BOARD_TOP 	:= tb_board

RTL_CORE	:= $(SRC_DIR)/core/hf_mod_interleaver.vhd
RTL_BITRATEIDGE	:= $(SRC_DIR)/uart/uart_trx.vhd \
			   $(SRC_DIR)/fifo/fifo_sync.vhd \
			   $(SRC_DIR)/bridge/uart_avst_bridge.vhd
RTL_TOP	:= $(SRC_DIR)/interleaver_top.vhd
RTL_ALL := $(RTL_CORE) $(RTL_BITRATEIDGE) $(RTL_TOP)

TOP		:= interleaver_top
CST		:= src/sdc/tangnano9k.cst
SDC		:= src/sdc/clock.sdc

# for run.py : run test on board
PORT ?= /dev/ttyUSB1
BAUD ?= 115200

# =====================================================================
# Housekeeping
# =====================================================================
.DEFAULT_GOAL	:= help
.DELETE_ON_ERROR:

.PHONY: help all oss gowin load load-oss load-gowin board-test board-compare report clean \
		sim sim-bridge sim-top regression wave wave-bridge wave-top

help:
	@grep -hE '^[a-zA-Z_-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf " %-14s %s\n", $$1, $$2}'

$(SIM_DIR) $(OSS_DIR) $(GW_DIR):
	mkdir -p $@

# =====================================================================
# Simulation (GHDL)
# =====================================================================
GHDL_FLAGS			:= --std=$(STD) --workdir=$(SIM_DIR)
GHDL_CFG_GENERICS	:= -gg_bit_rate=$(BITRATE) -gg_intl_mode=$(INTL)
GHDL_PATH_GENERICS  := -gg_golden_dir=$(GOLDEN) -gg_log_dir=$(SIM_DIR)
GHDL_SIM_GENERICS  	:= -gg_idle_clks=$(IDLE_CLKS) -gg_rand_ready=$(RAND_READY) -gg_rand_valid=$(RAND_VALID)

# $(1)=tb_sources $(2)=tb_top $(3)=wave_file $(4)=extra run args
define ghdl_run
$(GHDL) -a $(GHDL_FLAGS) $(1)
$(GHDL) -e $(GHDL_FLAGS) $(2)
$(GHDL) -r $(GHDL_FLAGS) $(2) --wave=$(3) $(4)
endef

sim: | $(SIM_DIR)             ## simulate interleaver core testbench
	$(call ghdl_run,$(RTL_CORE) $(TB_CORE),$(TB_CORE_TOP),$(SIM_DIR)/core.ghw,$(GHDL_CFG_GENERICS) $(GHDL_PATH_GENERICS) $(GHDL_SIM_GENERICS))

sim-bridge: | $(SIM_DIR)      ## simulate UART<->Avalon-ST bridge testbench
	$(call ghdl_run,$(RTL_BITRATEIDGE) $(TB_BITRATEIDGE),$(TB_BITRATEIDGE_TOP),$(SIM_DIR)/bridge.ghw,)

sim-top: | $(SIM_DIR)         ## simulate full board-level testbench
	$(call ghdl_run,$(RTL_ALL) $(TB_BOARD),$(TB_BOARD_TOP),$(SIM_DIR)/top.ghw,$(GHDL_CFG_GENERICS) $(GHDL_PATH_GENERICS) --stop-time=200ms)

wave:        ; $(GTKWAVE) $(SIM_DIR)/core.ghw   $(TB_DIR)/wave/wave_core.gtkw    ## open core waveform
wave-bridge: ; $(GTKWAVE) $(SIM_DIR)/bridge.ghw $(TB_DIR)/wave/wave_bridge.gtkw  ## open bridge waveform
wave-top:    ; $(GTKWAVE) $(SIM_DIR)/top.ghw    $(TB_DIR)/wave/wave_top.gtkw     ## open top waveform

regression:                   ## sweep bit rate / mode / random ready+valid, print a status table
	@if [ -t 1 ]; then grn=$$(printf '\033[32m'); red=$$(printf '\033[31m'); rst=$$(printf '\033[0m'); else grn=; red=; rst=; fi; \
	pass=0; fail=0; failed=""; \
	echo "ready / valid: off = always, on = random"; echo; \
	printf "%-8s %-6s %s%s%s%s\n" "bitrate" "intl" "ready=off  " "ready=off  " "ready=on   " "ready=on   "; \
	printf "%-8s %-6s %s%s%s%s\n" "" "" "valid=off  " "valid=on   " "valid=off  " "valid=on   "; \
	echo "-------------------------------------------------------------"; \
	for br in 150 300 600 1200; do \
	  for intl in short long; do \
	    printf "%-8s %-6s " $$br $$intl; \
	    for rr in false true; do \
	      for rv in false true; do \
	        tag="$${br}_$${intl}_rr-$${rr}_rv-$${rv}"; \
	        log=$(SIM_DIR)/$$tag.log; \
	        if $(MAKE) -s sim BITRATE=$$br INTL=$$intl RAND_READY=$$rr RAND_VALID=$$rv > $$log 2>&1 \
	           && grep -q "PASS: Log file matches reference file" $$log; then \
	          pass=$$((pass+1)); printf "%s%s%s       " "$$grn" PASS "$$rst"; \
	        else \
	          fail=$$((fail+1)); failed="$$failed $$tag"; printf "%s%s%s       " "$$red" FAIL "$$rst"; \
	        fi; \
	      done; \
	    done; \
	    echo; \
	  done; \
	done; \
	total=$$((pass+fail)); \
	echo "-------------------------------------------------------------"; \
	if [ $$fail -eq 0 ]; then \
	  printf "%sRegression: %s / %s passed%s\n" "$$grn" $$pass $$total "$$rst"; \
	else \
	  printf "%sRegression: %s / %s passed, %s failed%s\n" "$$red" $$pass $$total $$fail "$$rst"; \
	  echo "Failed cases (log: $(REGRESS_LOGS)/<case>.log):"; \
	  for c in $$failed; do echo "  $$c"; done; \
	  exit 1; \
	fi



# ============================================================
# Flow A: open-source (GHDL plugin + Yosys + nextpnr + gowin_pack)
# ============================================================
OSS_FS := $(OSS_DIR)/$(TOP).fs

oss: $(OSS_FS)                ## build bitstream with yosys + nextpnr

$(OSS_DIR)/$(TOP).json: $(RTL_ALL) | $(OSS_DIR)
	yosys -m ghdl -l $(OSS_DIR)/yosys.log -p \
	  "ghdl $(GHDL_CFG_GENERICS) --std=$(STD) $(RTL_ALL) -e $(TOP); synth_gowin -top $(TOP) -json $@"

$(OSS_DIR)/$(TOP)_pnr.json: $(OSS_DIR)/$(TOP).json $(CST)
	nextpnr-himbaechel --json $< --write $@ --device $(DEVICE) \
	  --vopt family=$(FAMILY) --vopt cst=$(CST) --sdc $(SDC) \
	  --report $(OSS_DIR)/pnr_report.json -l $(OSS_DIR)/nextpnr.log

$(OSS_FS): $(OSS_DIR)/$(TOP)_pnr.json
	$(GOWIN_PACK) -d $(FAMILY) -o $@ $<

# ============================================================
# Flow B: Gowin vendor tools (gw_sh)
# ============================================================
GW_FS := $(GW_DIR)/impl/pnr/$(TOP).fs

gowin: $(GW_FS)               ## build bitstream with Gowin gw_sh

$(GW_FS): $(RTL_ALL) $(CST) $(SDC) scripts/build.tcl | $(GW_DIR)
	cd $(GW_DIR) && \
	ROOT=$(CURDIR) TOP=$(TOP) GW_VER=$(GW_VER) DEVICE=$(DEVICE) \
	RTL="$(RTL_ALL)" CST=$(CST) SDC=$(SDC) \
	$(GW_SH) $(CURDIR)/scripts/build.tcl 2>&1 | tee build.log

# ============================================================
# Programming, reports, cleanup
# ============================================================
all: oss gowin                ## build both flows

load: load-gowin              ## flash (default: gowin bitstream)
load-oss: $(OSS_FS)           ## flash open-source bitstream
	openFPGALoader -b $(BOARD) $<
load-gowin: $(GW_FS)          ## flash Gowin bitstream
	openFPGALoader -b $(BOARD) $<

board-test:					  ## run on the board, then compare with golden 
	python board/run.py both --port $(PORT) --baud $(BAUD) --bitrate $(BITRATE) --intl $(INTL)
	python board/compare.py --bitrate $(BITRATE) --intl $(INTL)

board-compare:				  ## compare the latest board log with golden
	python board/compare.py --bitrate $(BITRATE) --intl $(INTL)

report:                       ## show nextpnr Fmax and list Gowin reports
	@jq '.fmax' $(OSS_DIR)/pnr_report.json
	@ls $(GW_DIR)/impl/pnr/*.tr* 2>/dev/null || true

clean:                        ## remove all build outputs
	rm -rf $(BUILD) board/__pycache__ tb/vectors/gen/__pycache__

