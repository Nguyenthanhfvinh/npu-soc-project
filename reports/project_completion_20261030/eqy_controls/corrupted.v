module gold(input clk, rst_n, d, output o);
reg q0,q1; always @(posedge clk or negedge rst_n)
if (!rst_n) begin q0<=0; q1<=0; end else begin q0<=d; q1<=q0; end
assign o=q0^q1; endmodule
module gate(input clk, rst_n, d, output o);
reg n0,n1; wire q0=~n0; wire q1=~n1;
always @(posedge clk or negedge rst_n)
if (!rst_n) begin n0<=1; n1<=1; end else begin n0<=~d; n1<=~n0; end
assign o=q0^q1; endmodule