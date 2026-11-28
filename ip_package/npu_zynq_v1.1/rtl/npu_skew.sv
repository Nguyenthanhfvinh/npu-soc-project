module npu_skew (
 input logic clk_i,rst_ni,ce_i,flush_i,input logic [63:0] data_i,
 input logic valid_i,input logic [3:0] lanes_i,
 output wire [63:0] data_o,output wire [7:0] valid_o
);
 for(genvar lane=0;lane<8;lane++) begin:skew
  if(lane==0) begin assign data_o[7:0]=data_i[7:0];assign valid_o[0]=valid_i && lanes_i>0;end
  else begin
   logic [lane*8-1:0] delay_data;logic [lane-1:0] delay_valid;
   always_ff @(posedge clk_i or negedge rst_ni) begin
    if(!rst_ni) begin delay_data<=0;delay_valid<=0;end
    else if(ce_i) begin
     if(flush_i) begin delay_data<=0;delay_valid<=0;end
     else begin
      delay_data<= (delay_data<<8) | (lane*8)'(data_i[lane*8+:8]);
      delay_valid<= (delay_valid<<1) | lane'(valid_i && lanes_i>lane);
     end
    end
   end
   assign data_o[lane*8+:8]=delay_data[(lane-1)*8+:8];assign valid_o[lane]=delay_valid[lane-1];
`ifndef SYNTHESIS
   SVA_07_skew_hold: assert property (@(posedge clk_i) disable iff(!rst_ni)
    !ce_i |=> $stable({delay_data,delay_valid}));
`endif
  end
 end
endmodule
