`timescale 1ns/1ps
// Visual replay of the production NPU: CSR -> AXI -> SRAM -> 64 PEs -> C.
// Performance comparison with actual CVA6 lives in run_benchmark.py.
module questa_tb;
 logic clk=0,rst_n=0;
 always #5 clk=~clk;
 logic csr_valid=0,csr_write=0;
 logic [63:0] csr_addr=0;
 logic [31:0] csr_wdata=0;
 wire csr_error,irq;
 wire [31:0] status,error_code;
 wire [63:0] araddr,awaddr,wdata;
 wire [7:0] arlen,awlen,wstrb;
 wire arvalid,awvalid,wvalid,wlast,rready,bready;
 wire arready,awready,wready,rvalid,rlast;
 wire [63:0] rdata;
 logic bvalid=0,reading=0,writing=0;
 logic [63:0] read_addr=0,write_addr=0;
 integer read_left=0,write_left=0;
 logic [63:0] memory[0:32767];
 integer cycles=0,started=0,job_cycles=0,read_beats=0,write_beats=0;
 logic passed=0;
 assign arready=!reading;
 assign awready=!writing && !bvalid;
 assign wready=writing && !bvalid;
 assign rvalid=reading;
 assign rlast=read_left==1;
 assign rdata=reading?memory[read_addr>>3]:64'b0;
 npu_top dut(
  .clk_i(clk),.rst_ni(rst_n),.external_fault_i(1'b0),
  .csr_valid_i(csr_valid),.csr_write_i(csr_write),.csr_addr_i(csr_addr),.csr_wdata_i(csr_wdata),.csr_wstrb_i(4'hf),
  .csr_error_o(csr_error),.irq_o(irq),.dma_addr_bits_i(7'd64),
  .ram_first_i(192'b0),.ram_last_i({128'b0,64'h3ffff}),.ram_region_valid_i(3'b001),
  .stage_ready_i(1'b1),.compute_ce_i(1'b1),
  .araddr_o(araddr),.awaddr_o(awaddr),.arlen_o(arlen),.awlen_o(awlen),
  .arvalid_o(arvalid),.awvalid_o(awvalid),.wvalid_o(wvalid),.wlast_o(wlast),.rready_o(rready),.bready_o(bready),
  .arready_i(arready),.awready_i(awready),.wready_i(wready),.rvalid_i(rvalid),.bvalid_i(bvalid),.rlast_i(rlast),
  .rdata_i(rdata),.rresp_i(2'b0),.bresp_i(2'b0),.rid_i(2'b0),.bid_i(2'b0),.wdata_o(wdata),.wstrb_o(wstrb),
  .fabric_isolated_i(1'b0),.domain_reset_done_i(1'b0),.old_responses_blocked_i(1'b0),
  .mon_status_o(status),.mon_error_o(error_code),
  .csr_ready_o(),.csr_rdata_o(),.arsize_o(),.awsize_o(),.arburst_o(),.awburst_o(),.arid_o(),.awid_o(),
  .isolate_req_o(),.isolation_ack_o(),.recovery_ack_o(),
  .mon_stage_valid_o(),.mon_stage_accept_o(),.mon_owner_o(),.mon_fault_hold_o(),
  .mon_kind_o(),.mon_tile_o(),.mon_chunk_o(),.mon_index_o(),.mon_job_id_o(),
  .mon_addr_o(),.mon_bytes_o(),.mon_rows_o(),.mon_cols_o(),.mon_valid_k_o(),
  .mon_clear_o(),.mon_last_k_o(),.mon_last_tile_o(),.mon_protocol_fault_o(),.mon_job_done_o(),
  .mon_irqstatus_o(),.mon_irqmask_o(),.mon_actioncount_o(),.mon_csrindex_o(),.mon_reject_o()
 );
 always @(posedge clk) if(rst_n)begin
  cycles<=cycles+1;
  if(arvalid && arready)begin
   if(araddr[2:0]!=0 || arlen>15 || araddr+8*(arlen+1)>64'h40000)$fatal(1,"Invalid AXI read");
   reading<=1;read_addr<=araddr;read_left<=arlen+1;
  end
  if(rvalid && rready)begin
   read_beats<=read_beats+1;read_addr<=read_addr+8;read_left<=read_left-1;
   if(read_left==1)reading<=0;
  end
  if(awvalid && awready)begin
   if(awaddr[2:0]!=0 || awlen>15 || awaddr+8*(awlen+1)>64'h40000)$fatal(1,"Invalid AXI write");
   writing<=1;write_addr<=awaddr;write_left<=awlen+1;
  end
  if(wvalid && wready)begin
   if(wlast!=(write_left==1))$fatal(1,"WLAST mismatch");
   for(integer lane=0;lane<8;lane++)if(wstrb[lane])memory[write_addr>>3][lane*8+:8]<=wdata[lane*8+:8];
   write_beats<=write_beats+1;write_addr<=write_addr+8;write_left<=write_left-1;
   if(write_left==1)begin writing<=0;bvalid<=1;end
  end
  if(bvalid && bready)bvalid<=0;
 end
 task automatic wr(input integer offset,input logic[31:0] value);
  @(negedge clk);csr_valid=1;csr_write=1;csr_addr=offset;csr_wdata=value;
  @(posedge clk);#1;if(csr_error)$fatal(1,"CSR rejected %h",offset);
  @(negedge clk);csr_valid=0;csr_write=0;
 endtask
 function automatic integer av(input integer i,q);return ((i*13+q*7+3)%31)-15;endfunction
 function automatic integer bv(input integer q,j);return ((q*11+j*3+1)%29)-14;endfunction
 integer expected,actual;
 initial begin
  for(integer i=0;i<32768;i++)memory[i]=0;
  for(integer q=0;q<64;q++)for(integer lane=0;lane<8;lane++)begin
   memory['h10000/8+q][lane*8+:8]=av(lane,q);
   memory['h20000/8+q][lane*8+:8]=bv(q,lane);
  end
  repeat(5)@(negedge clk);rst_n=1;
  wr('h20,'h10000);wr('h24,0);wr('h28,'h20000);wr('h2c,0);wr('h30,'h30000);wr('h34,0);
  wr('h38,8);wr('h3c,8);wr('h40,64);wr('h0c,3);
  started=cycles;wr('h04,1);
  wait(status[1] || status[2]);@(negedge clk);job_cycles=cycles-started;
  if(status[2] || error_code!=0)$fatal(1,"NPU error %d",error_code);
  if(!irq)$fatal(1,"DONE IRQ missing");
  for(integer i=0;i<8;i++)for(integer j=0;j<8;j++)begin
   expected=0;for(integer q=0;q<64;q++)expected+=av(i,q)*bv(q,j);
   actual=$signed(memory['h30000/8+(i*8+j)/2][((i*8+j)%2)*32+:32]);
   if(actual!==expected)$fatal(1,"C[%0d,%0d] got %0d expected %0d",i,j,actual,expected);
  end
  if(read_beats!=128 || write_beats!=32)$fatal(1,"DMA beat count mismatch");
  passed=1;
  $display("PASS: production NPU RTL 8x8x64, 64 exact outputs, %0d cycles, reads=%0d writes=%0d, IRQ DONE",job_cycles,read_beats,write_beats);
  repeat(10)@(negedge clk);$finish;
 end
 initial begin #1000000;$fatal(1,"Simulation watchdog");end
endmodule
