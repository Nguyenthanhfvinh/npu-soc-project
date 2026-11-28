VERILATOR ?= verilator
WFLAGS = -Wall -Wno-DECLFILENAME -Wno-UNUSEDSIGNAL -Wno-UNUSEDPARAM -Wno-PINCONNECTEMPTY -Wno-GENUNNAMED -Wno-SYNCASYNCNET
VFLAGS = --cc --exe --build $(WFLAGS)

.PHONY: all sim_r2 sim_top_r2 lint clean

all: sim_r2 sim_top_r2

lint:
	$(VERILATOR) --lint-only $(WFLAGS) -f npu_ip.f --top-module npu_top_r2

sim_r2:
	mkdir -p /tmp/npu_obj_r2 && cp tb/sim_r2_main.cpp /tmp/sim_r2_main.cpp
	$(VERILATOR) $(VFLAGS) --Mdir /tmp/npu_obj_r2 -f npu_ip.f tb/npu_r2_tb.sv /tmp/sim_r2_main.cpp --top-module npu_r2_tb
	/tmp/npu_obj_r2/Vnpu_r2_tb

sim_top_r2:
	mkdir -p /tmp/npu_obj_top_r2 && cp tb/sim_top_r2_main.cpp /tmp/sim_top_r2_main.cpp
	$(VERILATOR) $(VFLAGS) --Mdir /tmp/npu_obj_top_r2 -f npu_ip.f tb/npu_top_r2_tb.sv /tmp/sim_top_r2_main.cpp --top-module npu_top_r2_tb
	/tmp/npu_obj_top_r2/Vnpu_top_r2_tb

clean:
	rm -rf obj_dir /tmp/npu_obj_r2 /tmp/npu_obj_top_r2
