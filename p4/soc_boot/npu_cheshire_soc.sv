// Full pinned upstream Cheshire/CVA6 RTL. Simulation boot bypasses optional
// LLC; CVA6 private caches and the uncached carve-out remain active.
module npu_cheshire_soc(input logic clk_i,rst_ni,input wire [1:0] hang_i,input wire stale_replay_i,input wire [31:0] replay_epoch_i,
 output wire [47:0] mem_raddr_o,input wire [63:0] mem_rdata_i,
 output wire mem_valid_o,input wire mem_ready_i,output wire [47:0] mem_addr_o,output wire [63:0] mem_data_o,
 output wire [7:0] mem_strb_o,output wire [3:0] mem_id_o,output wire [31:0] mem_epoch_o,
 output wire [1:0] commit_valid_o,output wire [63:0] commit_pc0_o,commit_pc1_o,
 output wire [31:0] commit_insn0_o,commit_insn1_o,output wire cpu_sleep_o,cpu_meip_o,
 output wire [31:0] npu_status_o,npu_epoch_o,domain_epoch_o,reset_count_o,dropped_replays_o,retired_bytes_o,cancelled_beats_o,
 output wire isolation_ack_o,target_reset_o,target_reset_done_o,ddr_read_fire_o,output wire [3:0] ddr_read_id_o);
 import cheshire_pkg::*;
 glbl glbl();
 function automatic cheshire_cfg_t boot_cfg();
  cheshire_cfg_t c=cheshire_npu_cfg_pkg::npu_cfg();
  c.Bootrom=0;c.PlatformRom=64'h80000000;c.LlcNotBypass=0;
  c.Uart=0;c.I2c=0;c.SpiHost=0;c.Gpio=0;c.BusErr=0;
  return c;
 endfunction
 localparam cheshire_cfg_t Cfg=boot_cfg();
 `include "cheshire/typedef.svh"
 `CHESHIRE_TYPEDEF_ALL(,Cfg)
 axi_llc_req_t dram_req;axi_llc_rsp_t dram_rsp;
 assign ddr_read_fire_o=dram_req.r_ready && dram_rsp.r_valid;assign ddr_read_id_o=dram_rsp.r.id;
 axi_mst_req_t [0:0] master_req;axi_mst_rsp_t [0:0] master_rsp;
 reg_req_t [1:0] reg_req;reg_rsp_t [1:0] reg_rsp;
 wire npu_irq,isoreq,boundary_idle,npu_idle;wire [31:0] err;
 reg_req_t mmio;reg_rsp_t response;wire reset_select=mmio.addr==48'h03011014;
 assign mmio=reg_req[0].valid?reg_req[0]:reg_req[1];
 assign reg_rsp[0]=response;assign reg_rsp[1]=response;
 logic [12:0] watchdog;logic watchdog_fault;
 always_ff @(posedge clk_i or negedge rst_ni)begin
  if(!rst_ni)begin watchdog<=0;watchdog_fault<=0;end
  else begin
   watchdog_fault<=0;
   if(npu_status_o[0] && !npu_idle && !isoreq)begin
    if(watchdog==4095)begin watchdog_fault<=1;watchdog<=0;end else watchdog<=watchdog+1;
   end else watchdog<=0;
  end
 end
 wire software_reset_request=mmio.valid && mmio.write && reset_select && mmio.wdata==1 && mmio.wstrb==15 && isoreq;
 wire reset_request=software_reset_request ||
                    (isoreq && !target_reset_done_o);
 wire reset_error=reset_select && mmio.write && !software_reset_request;
 npu_target_reset_supervisor rstctl(.clk_i,.rst_ni,.request_i(reset_request),.isolate_i(isoreq),
  .target_idle_i(npu_idle && boundary_idle),.reset_o(target_reset_o),.reset_done_o(target_reset_done_o));
 wire nready,nerror;wire [31:0] nrdata;
 assign response='{ready:1'b1,error:reset_select?reset_error:nerror,rdata:reset_select?{30'b0,target_reset_done_o,target_reset_o}:nrdata};
 wire [47:0] nawa,nara;wire [7:0] nawl,narl,nws;wire [63:0] nwd;
 wire naw,nwv,nwl,nar,nrr,nbr;wire [1:0] nsize_ar,nsize_aw;
 always_comb begin
  master_req='0;
  master_req[0].aw.addr=nawa;master_req[0].aw.len=nawl;master_req[0].aw.size=3;master_req[0].aw.burst=1;
  master_req[0].aw_valid=naw;master_req[0].w.data=nwd;master_req[0].w.strb=nws;master_req[0].w.last=nwl;master_req[0].w_valid=nwv;master_req[0].b_ready=nbr;
  master_req[0].ar.addr=nara;master_req[0].ar.len=narl;master_req[0].ar.size=3;master_req[0].ar.burst=1;master_req[0].ar_valid=nar;master_req[0].r_ready=nrr;
 end
 npu_platform_wrapper npu(.clk_i,.rst_ni,.external_fault_i(watchdog_fault),.csr_valid_i(mmio.valid && !reset_select),.csr_write_i(mmio.write),.csr_addr_i(mmio.addr),.csr_wdata_i(mmio.wdata),.csr_wstrb_i(mmio.wstrb),
  .csr_ready_o(nready),.csr_error_o(nerror),.csr_rdata_o(nrdata),.irq_o(npu_irq),
  .awaddr_o(nawa),.awlen_o(nawl),.awvalid_o(naw),.awready_i(master_rsp[0].aw_ready),.wdata_o(nwd),.wstrb_o(nws),.wlast_o(nwl),.wvalid_o(nwv),.wready_i(master_rsp[0].w_ready),
  .bvalid_i(master_rsp[0].b_valid),.bresp_i(master_rsp[0].b.resp),.bid_i(master_rsp[0].b.id),.bready_o(nbr),
  .araddr_o(nara),.arlen_o(narl),.arvalid_o(nar),.arready_i(master_rsp[0].ar_ready),.rvalid_i(master_rsp[0].r_valid),.rdata_i(master_rsp[0].r.data),.rlast_i(master_rsp[0].r.last),.rresp_i(master_rsp[0].r.resp),.rid_i(master_rsp[0].r.id),.rready_o(nrr),
  .ddr_fence_ack_i(isoreq && npu_idle),.ddr_idle_i(npu_idle),.ddr_commit_i(mem_valid_o && mem_ready_i && mem_id_o==8),.ddr_commit_addr_i(mem_addr_o),.ddr_commit_epoch_i(mem_epoch_o),
  .isolate_req_o(isoreq),.isolation_ack_o,.recovery_ack_o(),.epoch_o(npu_epoch_o),.status_o(npu_status_o),.error_o(err),.owner_o(),.fault_o(),.suppressed_r_o(),.suppressed_b_o(),.action_index_o(),.action_count_o(),.boundary_idle_o(boundary_idle));
 wire dawr,dwr,darr,dbv,drv,drl;wire [1:0] dbr,drr;wire [3:0] dbid,drid;wire [63:0] drd;
 always_comb begin
  dram_rsp='0;dram_rsp.aw_ready=dawr;dram_rsp.w_ready=dwr;dram_rsp.ar_ready=darr;
  dram_rsp.b_valid=dbv;dram_rsp.b.id=dbid;dram_rsp.b.resp=dbr;
  dram_rsp.r_valid=drv;dram_rsp.r.id=drid;dram_rsp.r.resp=drr;dram_rsp.r.data=drd;dram_rsp.r.last=drl;
 end
 npu_ddr_queued_target ddr(.clk_i,.rst_ni,.iso_i(isoreq),.target_reset_i(target_reset_o),.npu_epoch_i(npu_epoch_o),.hang_i,.stale_replay_i,.replay_epoch_i,
  .awaddr_i(dram_req.aw.addr),.awlen_i(dram_req.aw.len),.awid_i(dram_req.aw.id),.awvalid_i(dram_req.aw_valid),.awready_o(dawr),
  .wdata_i(dram_req.w.data),.wstrb_i(dram_req.w.strb),.wlast_i(dram_req.w.last),.wvalid_i(dram_req.w_valid),.wready_o(dwr),
  .araddr_i(dram_req.ar.addr),.arlen_i(dram_req.ar.len),.arid_i(dram_req.ar.id),.arvalid_i(dram_req.ar_valid),.arready_o(darr),
  .bvalid_o(dbv),.bready_i(dram_req.b_ready),.bresp_o(dbr),.bid_o(dbid),.rvalid_o(drv),.rready_i(dram_req.r_ready),.rdata_o(drd),.rresp_o(drr),.rid_o(drid),.rlast_o(drl),
  .mem_raddr_o,.mem_rdata_i,.mem_valid_o,.mem_ready_i,.mem_addr_o,.mem_data_o,.mem_strb_o,.mem_id_o,.mem_epoch_o,.domain_epoch_o,.npu_idle_o(npu_idle),.dropped_replays_o,.reset_count_o,.retired_bytes_o,.cancelled_beats_o);
 assign commit_valid_o=soc.gen_cva6_cores[0].i_core_cva6.commit_ack;
 assign commit_pc0_o=soc.gen_cva6_cores[0].i_core_cva6.commit_instr_id_commit[0].pc;
 assign commit_pc1_o=soc.gen_cva6_cores[0].i_core_cva6.commit_instr_id_commit[1].pc;
 assign commit_insn0_o=soc.gen_cva6_cores[0].i_core_cva6.commit_instr_id_commit[0].ex.tval[31:0];
 assign commit_insn1_o=soc.gen_cva6_cores[0].i_core_cva6.commit_instr_id_commit[1].ex.tval[31:0];
 assign cpu_sleep_o=soc.gen_cva6_cores[0].i_core_cva6.halt_csr_ctrl;
 assign cpu_meip_o=soc.xeip[0][0];
 cheshire_soc #(.Cfg(Cfg),.axi_ext_llc_req_t(axi_llc_req_t),.axi_ext_llc_rsp_t(axi_llc_rsp_t),
 .axi_ext_mst_req_t(axi_mst_req_t),.axi_ext_mst_rsp_t(axi_mst_rsp_t),.axi_ext_slv_req_t(axi_slv_req_t),.axi_ext_slv_rsp_t(axi_slv_rsp_t),.reg_ext_req_t(reg_req_t),.reg_ext_rsp_t(reg_rsp_t)) soc(
 .clk_i,.rst_ni,.test_mode_i(1'b0),.boot_mode_i(2'b0),.rtc_i(1'b0),
 .axi_llc_mst_req_o(dram_req),.axi_llc_mst_rsp_i(dram_rsp),.axi_ext_mst_req_i(master_req),.axi_ext_mst_rsp_o(master_rsp),
 .axi_ext_slv_req_o(),.axi_ext_slv_rsp_i('0),.reg_ext_slv_req_o(reg_req),.reg_ext_slv_rsp_i(reg_rsp),
 .intr_ext_i(npu_irq),.intr_ext_o(),.xeip_ext_o(),.mtip_ext_o(),.msip_ext_o(),.dbg_active_o(),.dbg_ext_req_o(),.dbg_ext_unavail_i('0),
 .jtag_tck_i(1'b0),.jtag_trst_ni(1'b0),.jtag_tms_i(1'b0),.jtag_tdi_i(1'b0),.jtag_tdo_o(),.jtag_tdo_oe_o(),
 .uart_tx_o(),.uart_rx_i(1'b1),.uart_rts_no(),.uart_dtr_no(),.uart_cts_ni(1'b1),.uart_dsr_ni(1'b1),.uart_dcd_ni(1'b1),.uart_rin_ni(1'b1),
 .i2c_sda_o(),.i2c_sda_i(1'b1),.i2c_sda_en_o(),.i2c_scl_o(),.i2c_scl_i(1'b1),.i2c_scl_en_o(),
 .spih_sck_o(),.spih_sck_en_o(),.spih_csb_o(),.spih_csb_en_o(),.spih_sd_o(),.spih_sd_en_o(),.spih_sd_i('0),
 .gpio_i('0),.gpio_o(),.gpio_en_o(),.slink_rcv_clk_i('0),.slink_rcv_clk_o(),.slink_i('0),.slink_o(),
 .vga_hsync_o(),.vga_vsync_o(),.vga_red_o(),.vga_green_o(),.vga_blue_o(),.usb_clk_i(1'b0),.usb_rst_ni(1'b0),.usb_dm_i('0),.usb_dm_o(),.usb_dm_oe_o(),.usb_dp_i('0),.usb_dp_o(),.usb_dp_oe_o());
endmodule
module glbl;wire GSR=1'b0;wire GTS=1'b0;endmodule
