module tb_yosys_sample;
  logic clk=0;
  always #5 clk=~clk;
  logic rstn=0, start=0, clear=0, abort_req=0, row_we=0;
  logic start_stage=0, done_ready=0, dma_done_valid=0, c_re=0;
  logic [6:0] wp;
  logic [2:0] nt, row_idx;
  logic [3:0] rows;
  logic [8:0] row_words;
  logic [1:0] n_tile;
  logic [63:0] row_data;
  wire [1:0] ready, done, ok, quiesced, cmd, take_done, c_valid;
  wire [63:0] addr [2], c_data [2];
  wire [9:0] bytes [2];

`define POOL_BIND(idx) \
  .clk_i(clk), .rst_ni(rstn), .job_start_i(start), .sync_clear_i(clear), \
  .abort_i(abort_req), .pk_en_i(1'b1), .wp_i(wp), .nt_i(nt), .row_words_i(row_words), \
  .c_base_i(64'h1000_0ff8), .row_we_i(row_we), .row_i(row_idx), .rows_i(rows), \
  .n_tile_i(n_tile), .row_data_i(row_data), .stage_valid_i(start_stage), \
  .stage_ready_o(ready[idx]), .done_valid_o(done[idx]), .done_ok_o(ok[idx]), \
  .done_quiesced_o(quiesced[idx]), .done_ready_i(done_ready), .dma_cmd_valid_o(cmd[idx]), \
  .dma_cmd_addr_o(addr[idx]), .dma_cmd_bytes_o(bytes[idx]), .dma_cmd_ready_i(1'b1), \
  .dma_done_valid_i(dma_done_valid), .dma_done_ok_i(1'b1), .dma_done_quiesced_i(1'b1), \
  .dma_done_ready_o(take_done[idx]), .c_re_i(c_re), .c_data_o(c_data[idx]), .c_valid_o(c_valid[idx])
  pk_clean golden(`POOL_BIND(0));
  pk_sample mutant_i(`POOL_BIND(1));
`undef POOL_BIND

  int cycles=0, errors=0, emitted_words=0;
  logic [63:0] prng=64'h839347f5fa35819c;
  always @(posedge clk) begin
    cycles++;
    if (rstn) begin
      if ({ready[0], done[0], cmd[0], take_done[0], c_valid[0]} !==
          {ready[1], done[1], cmd[1], take_done[1], c_valid[1]} ||
          (done[0] && {ok[0],quiesced[0]} !== {ok[1],quiesced[1]}) ||
          (cmd[0] && {addr[0],bytes[0]} !== {addr[1],bytes[1]}) ||
          (c_valid[0] && c_data[0] !== c_data[1])) begin
        errors++;
        if (errors==1)
          $display("YOSYS_SAMPLE_MISMATCH cycle=%0d ready=%b done=%b cmd=%b addr=%h/%h bytes=%h/%h data=%h/%h",
                   cycles,ready,done,cmd,addr[0],addr[1],bytes[0],bytes[1],c_data[0],c_data[1]);
      end
      if (c_re && c_valid[0]) emitted_words++;
    end
    if (cycles>110000) $fatal(1,"clean reference timeout");
  end

  task automatic replay(input int h,w,tiles_n);
    @(negedge clk);
    wp=7'(w/2); nt=3'(tiles_n); row_words=9'(w*tiles_n/2);
    start=1; @(negedge clk); start=0;
    for (int mt=0; mt<(h*w+7)/8; mt++)
      for (int n=0; n<tiles_n; n++) begin
        rows=4'((h*w-8*mt > 8) ? 8 : h*w-8*mt);
        n_tile=2'(n);
        for (int i=0; i<8; i++) begin
          prng ^= prng<<13; prng ^= prng>>7; prng ^= prng<<17;
          row_idx=3'(i); row_data=prng; row_we=1;
          @(negedge clk); row_we=0; repeat(3) @(negedge clk);
        end
        while (!ready[0]) @(negedge clk);
        start_stage=1; @(negedge clk); start_stage=0;
        while (!done[0]) begin
          if (cmd[0]) begin
            int count;
            count=int'(bytes[0])/8;
            @(negedge clk);
            c_re=1; repeat(count) @(negedge clk);
            c_re=0; repeat(2) @(negedge clk);
            dma_done_valid=1; @(negedge clk); dma_done_valid=0;
          end else @(negedge clk);
        end
        done_ready=1; @(negedge clk); done_ready=0;
      end
  endtask
  initial begin
    repeat (3) @(negedge clk);
    rstn=1; clear=1; @(negedge clk); clear=0;
    replay(6,10,4);
    replay(8,128,4);
    replay(2,8,1);
    if (emitted_words<1000) $fatal(1,"clean reference coverage missing");
    $display("YOSYS_SAMPLE_RESULT errors=%0d cycles=%0d words=%0d",errors,cycles,emitted_words);
    $finish;
  end
endmodule
