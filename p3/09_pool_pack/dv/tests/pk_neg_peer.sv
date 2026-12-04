// ============================================================================================
//  TEST-ONLY FAULT-INJECTION PEER FOR TB NEGATIVE CONTROLS.  NOT RTL.  NEVER RTL EVIDENCE.
// ============================================================================================
// Purpose: drive controlled fixture replays into pk_tb_top + pk_props with one injected
// defect at a time (+INJECT=<mode>) to prove that R1 (High-1..4, Medium-4) and R2
// (H1, H2, M3, READY-drop P71/P72, non-vacuous LAST_DMA_WR) checks catch their exact faults
// and pass cleanly on +INJECT=none.
`timescale 1ns/1ps
module pk_dut (
  input  logic        aclk,
  input  logic        aresetn,
  input  logic [15:0] s_axil_awaddr,
  input  logic        s_axil_awvalid,
  output logic        s_axil_awready,
  input  logic [31:0] s_axil_wdata,
  input  logic [3:0]  s_axil_wstrb,
  input  logic        s_axil_wvalid,
  output logic        s_axil_wready,
  output logic [1:0]  s_axil_bresp,
  output logic        s_axil_bvalid,
  input  logic        s_axil_bready,
  input  logic [15:0] s_axil_araddr,
  input  logic        s_axil_arvalid,
  output logic        s_axil_arready,
  output logic [31:0] s_axil_rdata,
  output logic [1:0]  s_axil_rresp,
  output logic        s_axil_rvalid,
  input  logic        s_axil_rready,
  output logic [1:0]  m_awid,
  output logic [31:0] m_awaddr,
  output logic [7:0]  m_awlen,
  output logic [2:0]  m_awsize,
  output logic [1:0]  m_awburst,
  output logic        m_awlock,
  output logic [3:0]  m_awcache,
  output logic [2:0]  m_awprot,
  output logic [3:0]  m_awqos,
  output logic        m_awvalid,
  input  logic        m_awready,
  output logic [63:0] m_wdata,
  output logic [7:0]  m_wstrb,
  output logic        m_wlast,
  output logic        m_wvalid,
  input  logic        m_wready,
  input  logic [1:0]  m_bid,
  input  logic [1:0]  m_bresp,
  input  logic        m_bvalid,
  output logic        m_bready,
  output logic [1:0]  m_arid,
  output logic [31:0] m_araddr,
  output logic [7:0]  m_arlen,
  output logic [2:0]  m_arsize,
  output logic [1:0]  m_arburst,
  output logic        m_arlock,
  output logic [3:0]  m_arcache,
  output logic [2:0]  m_arprot,
  output logic [3:0]  m_arqos,
  output logic        m_arvalid,
  input  logic        m_arready,
  input  logic [1:0]  m_rid,
  input  logic [63:0] m_rdata,
  input  logic [1:0]  m_rresp,
  input  logic        m_rlast,
  input  logic        m_rvalid,
  output logic        m_rready,
  output logic        irq_o,
  output logic        obs_col_we,
  output logic [7:0]  obs_col_mt,
  output logic [2:0]  obs_col_nt,
  output logic [2:0]  obs_col_lane,
  output logic [63:0] obs_col_data,
  output logic        obs_buf_we,
  output logic        obs_buf_slot,
  output logic [7:0]  obs_buf_addr,
  output logic        obs_buf_odd,
  output logic [63:0] obs_buf_data,
  output logic        obs_buf_re,
  output logic        obs_buf_rslot,
  output logic [7:0]  obs_buf_raddr,
  output logic [63:0] obs_buf_rdata,
  output logic        obs_hold_valid,
  output logic        obs_tile_end,
  output logic        obs_emit_start,
  output logic        obs_emit_slot,
  output logic [2:0]  obs_emit_nt,
  output logic [10:0] obs_emit_tile,
  output logic        obs_cmd_valid,
  output logic [10:0] obs_cmd_tile,
  output logic [31:0] obs_cmd_addr,
  output logic [11:0] obs_cmd_bytes,
  output logic        obs_write_c_active,
  output logic        obs_write_c_silent,
  output logic        obs_scratch_we,
  output logic        obs_bg_done, obs_fg_retire, obs_mmio_ext,
  output logic        obs_col_any_we, obs_reset_complete, obs_recovery_ack,
  output logic        obs_job_launch, obs_pool_empty, obs_pk_geometry_empty,
  output logic        obs_compute_launch, obs_collect_launch,
  output logic        obs_bg_launch, obs_bg_retire,
  output logic        obs_action_step,
  output logic [16:0] obs_action_idx,
  output logic [2:0]  obs_action_kind,
  output logic [10:0] obs_action_tile,
  output logic [10:0] obs_tile_idx,
  output logic [1:0]  obs_phase,
  output logic        obs_wr_pend,
  output logic        obs_done_pulse,
  output logic        obs_mmio_effect, obs_rmw_active, obs_done_status, obs_protocol_fault,
  output logic        obs_mmio_committed,
  output logic [15:0] obs_mmio_addr,
  output logic [31:0] obs_mmio_data,
  output logic        obs_store_begin, obs_store_end
);
  string inject_mode = "none", vec_dir = "", only_job = "";
  logic [1:0] peer_phase;
  // Apply the real peer CSR write while presenting the prohibited phase.
  assign obs_phase = (inject_mode == "stage_in_validation" && obs_mmio_effect &&
                      obs_mmio_addr == 16'h2700 ||
                      inject_mode == "main_stage_in_validation" && obs_mmio_effect &&
                      obs_mmio_addr == 16'h0020) ? 2'd1 : peer_phase;
  initial begin
    void'($value$plusargs("INJECT=%s", inject_mode));
    void'($value$plusargs("VEC=%s", vec_dir));
    void'($value$plusargs("ONLY_JOB=%s", only_job));
  end

  // Minimal CSR state for negative-control replay
  logic [31:0] r_status = 32'd16, r_irq_en = 0, r_irq_st = 0, r_err = 0, r_reject = 0;
  logic [31:0] r_iso_stat = 0;
  logic [31:0] r_act_idx = 0, r_act_cnt = 0, r_last_wr = 0, wr_pend_cnt = 0;
  logic [31:0] x_ctrl = 0, x_pk_geom = 0, x_pk_sts = 0, x_wg_geom = 0, x_wg_sts = 0;
  logic [31:0] vgu_bias [32], vgu_m0 [32], vgu_sh [32];
  logic        start_req = 0, soft_rst_req = 0, iso_req = 0;
  logic        bready_r = 1'b1, rready_r = 1'b1;

  always @(posedge aclk) begin
    if (!aresetn || start_req) wr_pend_cnt <= 32'd0;
    else if (obs_wr_pend) wr_pend_cnt <= wr_pend_cnt + 32'd1;
  end

  // AXI4-Lite slave with proper stall behavior while response pending
  logic        aw_got = 0, w_got = 0;
  logic [15:0] aw_a = 0;
  logic [31:0] w_d = 0;
  logic [3:0]  w_s = 0;
  assign s_axil_awready = !aw_got && !s_axil_bvalid;
  assign s_axil_wready  = !w_got  && !s_axil_bvalid;
  assign s_axil_arready = !s_axil_rvalid;
  assign irq_o = |(r_irq_st & r_irq_en);
  assign obs_mmio_effect = aresetn && !s_axil_bvalid &&
    (aw_got || (s_axil_awvalid && s_axil_awready)) &&
    (w_got || (s_axil_wvalid && s_axil_wready));
  assign obs_mmio_committed = obs_mmio_effect;
  assign obs_mmio_addr = aw_got ? aw_a : s_axil_awaddr;
  assign obs_mmio_data = w_got ? w_d : s_axil_wdata;
  assign obs_done_status = r_irq_st[0];
  assign obs_protocol_fault = 0;
  logic peer_done_override = 0, peer_defer = 0, launch_already_seen = 0;
  assign obs_bg_done = peer_done_override || (obs_bg_retire && !peer_defer);
  assign obs_fg_retire = obs_action_step && !obs_bg_retire;
  assign obs_mmio_ext = obs_mmio_addr[15:12] == 4'h2;
  assign obs_col_any_we = obs_col_we;
  assign {obs_reset_complete, obs_recovery_ack, obs_job_launch} = '0;
  assign obs_pk_geometry_empty = 1;
  assign obs_pool_empty = 1;
  logic injected_compute = 0, injected_collect = 0;
  assign obs_compute_launch = injected_compute || obs_bg_launch ||
      (obs_action_step && obs_action_kind == 2 && !obs_bg_retire && !launch_already_seen);
  assign obs_collect_launch = injected_collect || (obs_action_step && obs_action_kind == 3);
  logic iso_peer_rmw = 0;
  assign obs_rmw_active = iso_peer_rmw || (obs_buf_we && obs_buf_odd);
  assign obs_store_end = m_bvalid && m_bready;

  function automatic bit is_unmapped(input logic [15:0] a);
    if (a == 16'h270C || a == 16'h2710 || a == 16'h27FC || a == 16'h26FC) return 1'b1;
    return 1'b0;
  endfunction

  always @(posedge aclk) begin
    if (!aresetn) begin
      aw_got <= 0; w_got <= 0; s_axil_bvalid <= 0; s_axil_rvalid <= 0;
      s_axil_bresp <= 0; s_axil_rresp <= 0; s_axil_rdata <= 0;
      r_status <= 32'd16; r_irq_en <= 0; r_irq_st <= 0; r_err <= 0; r_reject <= 0;
      r_iso_stat <= 0;
      x_ctrl <= 0; x_pk_geom <= 0; x_pk_sts <= 0; x_wg_geom <= 0; x_wg_sts <= 0;
      start_req <= 0; soft_rst_req <= 0; iso_req <= 0;
    end else begin
      start_req <= 0; soft_rst_req <= 0; iso_req <= 0;
      if (s_axil_awvalid && s_axil_awready) begin aw_got <= 1; aw_a <= s_axil_awaddr; end
      if (s_axil_wvalid  && s_axil_wready)  begin w_got  <= 1; w_d  <= s_axil_wdata; w_s <= s_axil_wstrb; end
      if ((aw_got || (s_axil_awvalid && s_axil_awready)) &&
          (w_got  || (s_axil_wvalid  && s_axil_wready))  && !s_axil_bvalid) begin
        logic [15:0] wa; logic [31:0] wd; logic [3:0] ws;
        wa = aw_got ? aw_a : s_axil_awaddr;
        wd = w_got  ? w_d  : s_axil_wdata;
        ws = w_got  ? w_s  : s_axil_wstrb;
        s_axil_bvalid <= 1; aw_got <= 0; w_got <= 0;
        if (is_unmapped(wa) || ws != 4'hF) begin
          s_axil_bresp <= 2'b10;
        end else begin
          s_axil_bresp <= 2'b00;
          case (wa)
            16'h0004: begin
              if (wd == 32'h1) begin
                if (r_status == 32'd1) r_reject <= 32'd1;
                else start_req <= 1'b1;
              end else if (wd == 32'h2) soft_rst_req <= 1'b1;
            end
            16'h000C: r_irq_en <= wd;
            16'h0010: r_irq_st <= r_irq_st & ~wd;
            16'h0018: r_reject <= r_reject & ~wd;
            16'h1000: begin
              if (wd[0]) begin iso_req <= 1'b1; r_iso_stat <= 32'h2; end
              else if (wd[1]) r_iso_stat <= 32'h6;
              else if (wd[2]) r_iso_stat <= 32'h0;
            end
            16'h2000: x_ctrl <= wd & 32'h0000_01FD; // bit1 PERF_CLEAR WO
            16'h2600: x_wg_geom <= wd & 32'h01FF_FFFF;
            16'h2700: x_pk_geom <= wd & 32'h0003_FFFF;
            default: begin
              if (wa >= 16'h2400 && wa < 16'h2480 && r_status != 32'd1)
                vgu_bias[(wa - 16'h2400) >> 2] <= wd;
              else if (wa >= 16'h2480 && wa < 16'h2500 && r_status != 32'd1)
                vgu_m0[(wa - 16'h2480) >> 2] <= wd;
              else if (wa >= 16'h2500 && wa < 16'h2580 && r_status != 32'd1)
                vgu_sh[(wa - 16'h2500) >> 2] <= wd;
            end
          endcase
        end
      end
      if (s_axil_bvalid && s_axil_bready) s_axil_bvalid <= 0;
      if (s_axil_arvalid && s_axil_arready) begin
        s_axil_rvalid <= 1;
        if (is_unmapped(s_axil_araddr)) begin
          s_axil_rresp <= 2'b10; s_axil_rdata <= 32'h0;
        end else begin
          s_axil_rresp <= 2'b00;
          case (s_axil_araddr)
            16'h0008: s_axil_rdata <= r_status;
            16'h0010: s_axil_rdata <= r_irq_st;
            16'h0014: s_axil_rdata <= r_err;
            16'h0018: s_axil_rdata <= r_reject;
            16'h1004: s_axil_rdata <= r_iso_stat;
            16'h0044: s_axil_rdata <= r_act_idx;
            16'h0048: s_axil_rdata <= r_act_cnt;
            16'h2000: s_axil_rdata <= x_ctrl;
            16'h2014: s_axil_rdata <= r_last_wr;
            16'h2600: s_axil_rdata <= x_wg_geom;
            16'h2608: s_axil_rdata <= x_wg_sts;
            16'h2700: s_axil_rdata <= x_pk_geom;
            16'h2704: s_axil_rdata <= 32'h0020_8001;
            16'h2708: s_axil_rdata <= x_pk_sts;
            default: begin
              if (s_axil_araddr >= 16'h2400 && s_axil_araddr < 16'h2480)
                s_axil_rdata <= vgu_bias[(s_axil_araddr - 16'h2400) >> 2];
              else s_axil_rdata <= 32'd0;
            end
          endcase
        end
      end else if (s_axil_rvalid && s_axil_rready) s_axil_rvalid <= 0;
    end
  end

  // AXI4 master defaults
  assign m_awid = 2'd0; assign m_awsize = 3'd3; assign m_awburst = 2'b01;
  assign m_awlock = 1'b0; assign m_awcache = 4'd0; assign m_awprot = 3'd0; assign m_awqos = 4'd0;
  assign m_arid = 2'd0; assign m_arsize = 3'd3; assign m_arburst = 2'b01;
  assign m_arlock = 1'b0; assign m_arcache = 4'd0; assign m_arprot = 3'd0; assign m_arqos = 4'd0;
  assign m_bready = bready_r;
  assign m_rready = rready_r;

  bit dropped_b_once, dropped_r_once, pulsed_short_wr;

  // Replay a legal HP0 burst and expose P72 during the first response.
  task automatic issue_axi_read(input logic [31:0] addr, input int nbeats);
    @(negedge aclk);
    m_araddr = addr; m_arlen = 8'(nbeats-1); m_arvalid = 1'b1;
    do @(posedge aclk); while (!m_arready);
    @(negedge aclk);
    m_arvalid = 1'b0;
    if (inject_mode == "drop_rready" && !dropped_r_once) begin
      rready_r = 1'b0;
      dropped_r_once = 1'b1;
      do @(posedge aclk); while (!m_rvalid);
      // One cycle with rvalid && !rready -> P_R_READY_ON_VALID fires!
      @(negedge aclk);
      rready_r = 1'b1;
    end
    do @(posedge aclk); while (!(m_rvalid && m_rready && m_rlast));
  endtask

  task automatic replay_read_volume(input logic [31:0] base, input int nbytes);
    int remaining, beats;
    logic [31:0] addr;
    remaining = nbytes;
    addr = base;
    while (remaining > 0) begin
      beats = remaining / 8;
      if (beats > 16) beats = 16;
      if (beats * 8 > 4096 - int'(addr[11:0])) beats = (4096 - int'(addr[11:0])) / 8;
      issue_axi_read(addr, beats);
      addr += 8*beats;
      remaining -= 8*beats;
    end
  endtask

  // Replay helper task for one AXI4 write burst
  task automatic issue_axi_burst(input logic [31:0] addr, input int nbeats, input logic [63:0] data_q [$]);
    logic [7:0] blen;
    blen = nbeats - 1;
    @(negedge aclk);
    obs_store_begin = 1;
    @(negedge aclk);
    obs_store_begin = 0;
    m_awaddr = addr; m_awlen = blen; m_awvalid = 1;
    if (inject_mode == "disconn_wr_pend") obs_wr_pend = 1'b0;
    else if (inject_mode == "short_wr_pend") begin
      if (!pulsed_short_wr) begin obs_wr_pend = 1'b1; pulsed_short_wr = 1'b1; end
      else obs_wr_pend = 1'b0;
    end else obs_wr_pend = 1'b1;
    do @(posedge aclk); while (!m_awready);
    @(negedge aclk); m_awvalid = 0;
    if (inject_mode == "short_wr_pend") obs_wr_pend = 1'b0;
    for (int i = 0; i < nbeats; i++) begin
      m_wdata = data_q[i]; m_wstrb = 8'hFF; m_wlast = (i == nbeats - 1); m_wvalid = 1;
      do @(posedge aclk); while (!m_wready);
      @(negedge aclk);
    end
    m_wvalid = 0; m_wlast = 0;
    if (inject_mode == "drop_bready" && !dropped_b_once) begin
      bready_r = 1'b0;
      dropped_b_once = 1'b1;
      do @(posedge aclk); while (!m_bvalid);
      // One cycle with bvalid && !bready -> P_B_READY_ON_VALID fires!
      @(negedge aclk);
      bready_r = 1'b1;
    end
    do @(posedge aclk); while (!(m_bvalid && m_bready));
    @(negedge aclk); obs_wr_pend = 0;
  endtask

  initial begin
    obs_store_begin = 0;
    m_awaddr = 0; m_awlen = 0; m_awvalid = 0;
    m_wdata = 0; m_wstrb = 0; m_wlast = 0; m_wvalid = 0;
    m_araddr = 0; m_arlen = 0; m_arvalid = 0;
    bready_r = 1'b1; rready_r = 1'b1;
    {obs_col_we, obs_col_mt, obs_col_nt, obs_col_lane, obs_col_data} = '0;
    {obs_buf_we, obs_buf_slot, obs_buf_addr, obs_buf_odd, obs_buf_data} = '0;
    {obs_buf_re, obs_buf_rslot, obs_buf_raddr, obs_buf_rdata} = '0;
    {obs_hold_valid, obs_tile_end, obs_emit_start, obs_emit_slot, obs_emit_nt, obs_emit_tile} = '0;
    {obs_cmd_valid, obs_cmd_tile, obs_cmd_addr, obs_cmd_bytes} = '0;
    {obs_write_c_active, obs_write_c_silent, obs_scratch_we} = '0;
    {obs_bg_launch, obs_bg_retire} = 0;
    {obs_action_step, obs_action_idx, obs_action_kind, obs_action_tile, obs_tile_idx} = '0;
    {peer_phase, obs_wr_pend, obs_done_pulse} = '0;

    forever begin
      @(posedge aclk);
      if (soft_rst_req) begin
        r_status <= 32'd16; r_err <= 0; x_pk_sts <= 0; x_wg_sts <= 0;
        peer_phase <= 0; obs_write_c_active <= 0;
      end else if (start_req) begin
        string jd;
        int fd, n, act_limit, act_per_tile, t_idx, rem_a, kind_a, action_index;
        bit reorder_compute;
        longint unsigned v, v2, v3, v4;
        logic [63:0] w;
        longint unsigned kv [string];
        logic [63:0] c_map [longint unsigned];
        logic [10:0] cmd_t [$]; logic [7:0] cmd_py [$]; logic [31:0] cmd_a [$]; logic [11:0] cmd_b [$];
        logic [7:0]  col_mt [$]; logic [2:0] col_nt [$], col_ln [$]; logic [63:0] col_d [$];
        logic        buf_s [$], buf_o [$]; logic [7:0] buf_a [$]; logic [63:0] buf_d [$];
        logic [7:0]  erd_py [$], erd_a [$]; logic erd_s [$]; logic [63:0] erd_d [$];
        string line, key;
        bit aborted_mid;

        jd = {vec_dir, "/", only_job};
        dropped_b_once = 0; dropped_r_once = 0; pulsed_short_wr = 0;
        aborted_mid = 0;
        r_status <= 32'd1; x_pk_sts <= 0; x_wg_sts <= 0; r_err <= 0;
        kv.delete(); c_map.delete();
        fd = $fopen({jd, "/job.txt"}, "r");
        while (!$feof(fd)) begin
          line = ""; n = $fgets(line, fd);
          if (n > 1 && $sscanf(line, "%s %h", key, v) == 2) kv[key] = v;
        end
        $fclose(fd);

        // Supply the positive validation witness for the peer replay.
        @(negedge aclk); peer_phase = 2'd1;
        repeat (4) @(negedge aclk);
        peer_phase = 2'd0;

        // Rejected job path
        if (kv["exp_err"] != 0) begin
          @(negedge aclk);
          if (inject_mode == "reject_scratch") begin
            obs_scratch_we = 1; @(posedge aclk); @(negedge aclk); obs_scratch_we = 0;
          end
          r_status <= 32'd4; r_err <= kv["exp_err"][31:0];
          x_pk_sts <= kv["exp_pk_reason"][31:0]; x_wg_sts <= kv["exp_wg_reason"][31:0];
          r_irq_st <= 32'd2;
          continue;
        end

        // Load fixtures for replay
        fd = $fopen({jd, "/exp_c.txt"}, "r");
        begin logic [7:0] m; while ($fscanf(fd, "%h %h %h\n", v, w, m) == 3) c_map[v] = w; end
        $fclose(fd);
        fd = $fopen({jd, "/exp_cmd.txt"}, "r");
        while ($fscanf(fd, "%h %h %h %h\n", v, v2, v3, v4) == 4) begin
          cmd_t.push_back(v[10:0]); cmd_py.push_back(v2[7:0]); cmd_a.push_back(v3[31:0]); cmd_b.push_back(v4[11:0]);
        end
        $fclose(fd);
        fd = $fopen({jd, "/exp_col.txt"}, "r");
        while ($fscanf(fd, "%h %h %h %h %h\n", v, v2, v3, v4, w) == 5) begin
          col_mt.push_back(v[7:0]); col_nt.push_back(v2[2:0]); col_ln.push_back(v3[2:0]); col_d.push_back(w);
        end
        $fclose(fd);
        fd = $fopen({jd, "/exp_buf.txt"}, "r");
        while ($fscanf(fd, "%h %h %h %h\n", v, v2, v3, w) == 4) begin
          buf_s.push_back(v[0]); buf_a.push_back(v2[7:0]); buf_o.push_back(v3[0]); buf_d.push_back(w);
        end
        $fclose(fd);
        fd = $fopen({jd, "/exp_emit_rd.txt"}, "r");
        while ($fscanf(fd, "%h %h %h %h\n", v, v2, v3, w) == 4) begin
          erd_py.push_back(v[7:0]); erd_s.push_back(v2[0]); erd_a.push_back(v3[7:0]); erd_d.push_back(w);
        end
        $fclose(fd);

        // One legal HP0 read from A (exercises P72 P_R_READY_ON_VALID + drop_rready)
        if (inject_mode == "pending_during_read") begin
          @(negedge aclk);
          obs_wr_pend = 1;
        end
        replay_read_volume(kv["a_base"][31:0], int'(kv["exp_a_bytes"]) -
                                             (inject_mode == "a_read_short" ? 8 : 0));
        replay_read_volume(kv["b_base"][31:0], int'(kv["exp_b_bytes"]) -
                                             (inject_mode == "b_read_short" ? 8 : 0));
        if (inject_mode == "pending_during_read") begin
          @(negedge aclk);
          obs_wr_pend = 0;
        end

        // M3 mid-job restage window (supports baseline restage_collect, sticky_reject, restage_wrong_phase)
        if (kv["restage_phase"] != 0) begin
          if (inject_mode == "sticky_reject") begin
            r_reject <= 32'd1; // pre-existing sticky REJECT before busy START!
          end
          @(negedge aclk);
          peer_phase = kv["restage_phase"][1:0];
          if (inject_mode == "restage_wrong_phase") begin
            // Hold target phase just 1 cycle to wake TB trigger, then leave phase BEFORE X_PK_GEOM handshake!
            @(posedge aclk);
            @(negedge aclk);
            peer_phase = (kv["restage_phase"][1:0] == 2'd2) ? 2'd3 : 2'd2;
          end
          if (inject_mode == "ctrl_wrong_phase") begin
            wait (s_axil_bvalid);
            @(negedge aclk);
            peer_phase = 2'd3;
          end
          repeat (60) @(posedge aclk);
        end

        // Explicit PK-F-02 retirement permutations with independently driven launch events.
        act_per_tile = (3 * kv["q"][31:0]) + 2;
        act_limit = (inject_mode == "drop_final_act") ? (kv["exp_actions"][31:0] - 1) : kv["exp_actions"][31:0];
        if (inject_mode == "pending_at_done") act_limit = 2;
        reorder_compute = inject_mode inside {"legal_background", "launch_too_early",
                                            "collect_too_early", "launch_same_edge", "coincident_ok",
                                            "retire_one_late", "defer_without_fg", "wrong_deferred_index",
                                            "collect_same_edge"};
        for (int a = 0; a < act_limit; a++) begin
          action_index = a;
          if (inject_mode == "swap_reads" && a inside {0, 1}) action_index = 1 - a;
          if ((inject_mode inside {"duplicate_action", "sb_count_cap"}) && a == 1) action_index = 0;
          if (reorder_compute && a inside {2, 3, 4})
            action_index = (a == 4) ? 2 : a + 1;
          t_idx = action_index / act_per_tile;
          rem_a = action_index % act_per_tile;
          kind_a = (rem_a < 3 * kv["q"][31:0]) ? (rem_a % 3) : (3 + (rem_a - 3 * kv["q"][31:0]));
          if (inject_mode == "wrong_act_kind" && kind_a == 3) kind_a = 4;
          @(negedge aclk);
          if (reorder_compute && a == 2) begin
            obs_action_step = 0;
            obs_bg_launch = 1;
            @(negedge aclk);
            obs_bg_launch = 0;
          end
          launch_already_seen = a == 5 && inject_mode == "coincident_ok";
          peer_done_override = a == 3 &&
              inject_mode inside {"coincident_ok", "retire_one_late", "wrong_deferred_index", "collect_same_edge"};
          if (peer_done_override) peer_defer = 1;
          if (a == 4 && inject_mode == "defer_without_fg") begin
            obs_action_step = 0;
            peer_done_override = 1;
            peer_defer = 1;
            @(negedge aclk);
            peer_done_override = 0;
          end
          if (a == 4 && inject_mode inside {"launch_too_early", "collect_too_early", "retire_one_late"}) begin
            obs_action_step = 0;
            injected_compute = inject_mode != "collect_too_early";
            injected_collect = inject_mode == "collect_too_early";
            @(negedge aclk);
          end
          // Coincidence also violates the strict-before deadline.
          injected_compute = a == 4 && inject_mode inside {"launch_same_edge", "coincident_ok",
                                                           "wrong_deferred_index"};
          injected_collect = a == 4 && inject_mode == "collect_same_edge";
          obs_bg_retire = reorder_compute && a == 4;
          peer_phase = (inject_mode == "late_abort") ? 2'd1 : ((kind_a == 4) ? 2'd3 : 2'd2);
          obs_tile_idx = t_idx[10:0];
          obs_action_step = 1'b1;
          obs_action_idx = (inject_mode == "action_reorder" && a == 2) ? 17'(a + 1) : 17'(action_index);
          if (a == 4 && inject_mode == "wrong_deferred_index") obs_action_idx = 17'd3;
          obs_action_tile = t_idx[10:0];
          obs_action_kind = kind_a[2:0];
          @(posedge aclk);
          if (soft_rst_req) begin aborted_mid = 1; break; end
        end
        @(negedge aclk);
        obs_action_step = 1'b0;
        obs_bg_retire = 0;
        peer_done_override = 0;
        peer_defer = 0;
        launch_already_seen = 0;
        injected_compute = 0;
        injected_collect = 0;
        if (inject_mode == "pending_at_done") begin
          obs_bg_launch = 1;
          @(negedge aclk);
          obs_bg_launch = 0;
        end
        if (aborted_mid) begin
          peer_phase = 2'd0; r_status <= 32'd16; r_err <= 0; x_pk_sts <= 0;
          continue;
        end

        // Abort phase=2 trigger (omitted on inject_mode == "late_abort"!)
        if (kv["abort_phase"] == 2 && kv["abort_after_aw"] == 0 && inject_mode != "late_abort") begin
          @(negedge aclk); peer_phase = 2'd2;
          for (int k = 0; k < 25; k++) begin
            @(posedge aclk);
            if (soft_rst_req) begin aborted_mid = 1; break; end
          end
          @(negedge aclk); peer_phase = 0;
          r_status <= 32'd16; r_err <= 0; x_pk_sts <= 0;
          continue;
        end

        // Replay a collector prefix and a live odd-row RMW for the isolation control.
        if (kv["iso_abort_bus"] != 0 && kv["abort_bus_cond"] == 1) begin
          int first_odd, width;
          width = int'(kv["wout"]);
          first_odd = 0;
          @(negedge aclk); peer_phase = 2'd2;
          for (int i = 0; i < buf_d.size(); i++) begin
            if (buf_o[i]) begin
              first_odd = i;
              break;
            end
            @(negedge aclk);
            obs_buf_we = 1; obs_buf_slot = buf_s[i]; obs_buf_addr = buf_a[i];
            obs_buf_odd = buf_o[i]; obs_buf_data = buf_d[i];
            @(posedge aclk);
          end
          @(negedge aclk); obs_buf_we = 0;
          for (int i = 0; i < col_d.size(); i++) begin
            int spatial;
            spatial = 8 * int'(col_mt[i]) + int'(col_ln[i]);
            obs_col_we = 1; obs_col_mt = col_mt[i]; obs_col_nt = col_nt[i];
            obs_col_lane = col_ln[i]; obs_col_data = col_d[i];
            @(posedge aclk);
            @(negedge aclk);
            if ((spatial / width) % 2 == 1 && (spatial % width) % 2 == 0) break;
          end
          obs_col_we = 0;
          iso_peer_rmw = 1;
          obs_buf_we = 1; obs_buf_slot = buf_s[first_odd]; obs_buf_addr = buf_a[first_odd];
          obs_buf_odd = buf_o[first_odd]; obs_buf_data = buf_d[first_odd];
          @(negedge aclk); obs_buf_we = 0;
          for (int k = 0; k < 40; k++) begin
            @(posedge aclk);
            if (iso_req) break;
          end
          @(negedge aclk);
          iso_peer_rmw = 0;
          if (inject_mode == "iso_done_leak")
            r_irq_st <= 32'd1; // Illegal DONE once isolation has taken effect.
          peer_phase = 2'd0;
          r_status <= 32'd16; r_err <= 0; x_pk_sts <= 0;
          continue;
        end

        // Collector replay (omitted on drop_col)
        @(negedge aclk); peer_phase = (inject_mode == "late_abort") ? 2'd1 : 2'd2;
        if (!(inject_mode inside {"drop_col", "sb_count_cap"})) begin
          for (int i = 0; i < col_d.size(); i++) begin
            @(negedge aclk);
            obs_col_we = 1; obs_col_mt = col_mt[i]; obs_col_nt = col_nt[i];
            obs_col_lane = col_ln[i]; obs_col_data = col_d[i];
            @(posedge aclk);
          end
          @(negedge aclk); obs_col_we = 0;
        end

        // H2 abort_mid_emit (abort_after_aw > 0): write row 0, emit 1 AW in phase 3 (or 0 on abort_emit_phase0!)
        if (kv["pk_en"] && kv["abort_after_aw"] != 0) begin
          logic [63:0] dq [$];
          int nb;
          for (int i = 0; i < buf_d.size(); i++) begin
            if (i > 0 && buf_s[i] != buf_s[0]) break;
            @(negedge aclk);
            obs_buf_we = 1; obs_buf_slot = buf_s[i]; obs_buf_addr = buf_a[i];
            obs_buf_odd = buf_o[i]; obs_buf_data = buf_d[i];
            @(posedge aclk);
          end
          @(negedge aclk); obs_buf_we = 0;
          peer_phase = (inject_mode == "abort_emit_phase0") ? 2'd0 : 2'd3;
          obs_tile_idx = cmd_t[0];
          obs_write_c_active = 1'b1;
          obs_emit_start = 1'b1; obs_emit_slot = cmd_py[0][0];
          obs_emit_nt = kv["nt"][2:0] - 3'd1; obs_emit_tile = cmd_t[0];
          @(posedge aclk); @(negedge aclk); obs_emit_start = 1'b0;
          obs_cmd_valid = 1'b1; obs_cmd_tile = cmd_t[0];
          obs_cmd_addr = cmd_a[0]; obs_cmd_bytes = cmd_b[0];
          @(posedge aclk); @(negedge aclk); obs_cmd_valid = 1'b0;
          nb = (cmd_b[0] > 128) ? 16 : (cmd_b[0] / 8);
          for (int b = 0; b < nb; b++) dq.push_back(c_map[cmd_a[0] + 8*b]);
          issue_axi_burst(cmd_a[0], nb, dq);
          for (int k = 0; k < 25; k++) begin
            @(posedge aclk);
            if (soft_rst_req) break;
          end
          @(negedge aclk); peer_phase = 2'd0; obs_write_c_active = 1'b0;
          r_status <= 32'd16; r_err <= 0; x_pk_sts <= 0;
          continue;
        end

        // Row-by-row replay for non-straddling PK jobs (keeps peak_slots=1 and prevents slot reuse overwrite)
        if (kv["pk_en"] && kv["exp_peak_slots"] == 1 &&
            !(inject_mode inside {"drop_buf", "no_peak1", "no_peak2", "extra_peak2", "drop_emit", "skip_bresp_err",
                                  "oversize_cmd", "burst_cross_cmd", "reorder_cmd"})) begin
          int bi, ei, ci, nb, cur_py;
          bi = 0; ei = 0; ci = 0;
          for (cur_py = 0; cur_py < kv["hp"][31:0]; cur_py++) begin
            @(negedge aclk); peer_phase = (inject_mode == "late_abort") ? 2'd1 : 2'd2;
            while (bi < buf_d.size() && buf_s[bi] == cur_py[0]) begin
              @(negedge aclk);
              obs_buf_we = 1'b1; obs_buf_slot = buf_s[bi]; obs_buf_addr = buf_a[bi];
              obs_buf_odd = buf_o[bi]; obs_buf_data = buf_d[bi];
              @(posedge aclk);
              bi++;
            end
            @(negedge aclk); obs_buf_we = 1'b0;
            peer_phase = (inject_mode == "late_abort") ? 2'd1 : 2'd3;
            while (ei < erd_d.size() && int'(erd_py[ei]) == cur_py) begin
              int idx_use;
              idx_use = ei;
              if (inject_mode == "bad_emit_rd" && ei == 0 && erd_d.size() > 1) idx_use = 1;
              else if (inject_mode == "bad_emit_rd" && ei == 1) idx_use = 0;
              @(negedge aclk);
              obs_buf_re = 1'b1; obs_buf_rslot = erd_s[idx_use];
              obs_buf_raddr = erd_a[idx_use]; obs_buf_rdata = erd_d[idx_use];
              @(posedge aclk);
              ei++;
            end
            @(negedge aclk); obs_buf_re = 1'b0;
            if (ci < cmd_a.size() && int'(cmd_py[ci]) == cur_py) begin
              int first_c;
              first_c = ci;
              @(negedge aclk);
              obs_tile_idx = cmd_t[ci];
              obs_write_c_active = (inject_mode == "wr_outside_write_c") ? 1'b0 : 1'b1;
              obs_emit_start = 1'b1; obs_emit_slot = cmd_py[ci][0];
              obs_emit_nt = kv["nt"][2:0] - 3'd1; obs_emit_tile = cmd_t[ci];
              if (inject_mode != "same_edge_emit") begin
                @(posedge aclk); @(negedge aclk); obs_emit_start = 1'b0;
              end
              while (ci < cmd_a.size() && int'(cmd_py[ci]) == cur_py) begin
                if (inject_mode == "gap_overlap" && ci == first_c + 1) begin
                  @(negedge aclk); obs_tile_idx = cmd_t[ci] + 11'd1;
                  @(posedge aclk); @(negedge aclk); obs_tile_idx = cmd_t[ci];
                end
                if (!obs_emit_start) @(negedge aclk);
                obs_tile_idx = cmd_t[ci];
                obs_write_c_active = (inject_mode == "wr_outside_write_c") ? 1'b0 : 1'b1;
                obs_cmd_valid = 1'b1; obs_cmd_tile = cmd_t[ci];
                obs_cmd_addr = cmd_a[ci]; obs_cmd_bytes = cmd_b[ci];
                @(posedge aclk); @(negedge aclk); obs_cmd_valid = 1'b0; obs_emit_start = 1'b0;
                for (int off = 0; off < cmd_b[ci]; off += 128) begin
                  logic [63:0] dq [$]; dq.delete();
                  nb = ((cmd_b[ci] - off) > 128) ? 16 : ((cmd_b[ci] - off) / 8);
                  for (int b = 0; b < nb; b++) dq.push_back(c_map[cmd_a[ci] + off + 8*b]);
                  if (inject_mode == "tile_overlap" && ci == 0 && off == 0) begin
                    @(negedge aclk); obs_tile_idx = cmd_t[ci] + 11'd1;
                  end
                  issue_axi_burst(cmd_a[ci] + off, nb, dq);
                end
                ci++;
              end
              @(negedge aclk); obs_write_c_active = 1'b0;
            end
          end
        end else begin
          // Straddling PK jobs (peak_slots=2) or special fault-injection modes or non-PK jobs
          if (kv["pk_en"] && inject_mode != "drop_buf" && inject_mode != "no_peak1") begin
            for (int i = 0; i < buf_d.size(); i++) begin
              @(negedge aclk);
              if (inject_mode == "no_peak2" && i > 0 && buf_s[i] != buf_s[i-1]) begin
                obs_tile_idx = cmd_t[0];
                obs_emit_start = 1; obs_emit_slot = buf_s[i-1];
                obs_emit_nt = kv["nt"][2:0] - 3'd1; obs_emit_tile = cmd_t[0];
                @(posedge aclk); @(negedge aclk); obs_emit_start = 0;
              end
              obs_buf_we = 1; obs_buf_slot = buf_s[i]; obs_buf_addr = buf_a[i];
              obs_buf_odd = buf_o[i]; obs_buf_data = buf_d[i];
              @(posedge aclk);
            end
            @(negedge aclk); obs_buf_we = 0;
          end

          if (kv["pk_en"]) begin
            if (inject_mode == "skip_bresp_err") begin
              @(negedge aclk);
              peer_phase = 2'd0;
              r_act_idx <= kv["exp_actions"][31:0]; r_act_cnt <= kv["exp_actions"][31:0];
              r_last_wr <= 32'd1; r_status <= 32'd2; r_irq_st <= 32'd1;
              continue;
            end

            // Emit reads (omitted on drop_emit; swapped on bad_emit_rd)
            @(negedge aclk); peer_phase = 2'd3;
            if (inject_mode != "drop_emit") begin
              for (int i = 0; i < erd_d.size(); i++) begin
                int idx_use;
                idx_use = i;
                if (inject_mode == "bad_emit_rd" && i == 0 && erd_d.size() > 1) idx_use = 1;
                else if (inject_mode == "bad_emit_rd" && i == 1) idx_use = 0;
                @(negedge aclk);
                obs_buf_re = 1; obs_buf_rslot = erd_s[idx_use];
                obs_buf_raddr = erd_a[idx_use]; obs_buf_rdata = erd_d[idx_use];
                @(posedge aclk);
              end
              @(negedge aclk); obs_buf_re = 0;
            end

            if (inject_mode == "oversize_cmd") begin
              @(negedge aclk);
              obs_tile_idx = cmd_t[0]; obs_write_c_active = 1'b1;
              obs_emit_start = 1; obs_emit_slot = cmd_py[0][0];
              obs_emit_nt = kv["nt"][2:0] - 3'd1; obs_emit_tile = cmd_t[0];
              @(posedge aclk); @(negedge aclk); obs_emit_start = 0;
              obs_cmd_valid = 1; obs_cmd_tile = cmd_t[0];
              obs_cmd_addr = cmd_a[0]; obs_cmd_bytes = 12'd640;
              @(posedge aclk); @(negedge aclk); obs_cmd_valid = 0;
              for (int off = 0; off < 640; off += 128) begin
                logic [63:0] dq [$]; dq.delete();
                for (int b = 0; b < 16; b++) dq.push_back(c_map[cmd_a[0] + off + 8*b]);
                issue_axi_burst(cmd_a[0] + off, 16, dq);
              end
              @(negedge aclk); obs_write_c_active = 1'b0;
            end else if (inject_mode == "burst_cross_cmd") begin
              @(negedge aclk);
              obs_tile_idx = cmd_t[0]; obs_write_c_active = 1'b1;
              obs_emit_start = 1; obs_emit_slot = cmd_py[0][0];
              obs_emit_nt = kv["nt"][2:0] - 3'd1; obs_emit_tile = cmd_t[0];
              @(posedge aclk); @(negedge aclk); obs_emit_start = 0;
              for (int c = 0; c < cmd_a.size(); c++) begin
                @(negedge aclk);
                obs_tile_idx = cmd_t[c]; obs_cmd_valid = 1; obs_cmd_tile = cmd_t[c];
                obs_cmd_addr = cmd_a[c]; obs_cmd_bytes = cmd_b[c];
                @(posedge aclk); @(negedge aclk); obs_cmd_valid = 0;
              end
              begin
                int sizes [6];
                longint unsigned cur_a;
                sizes = '{128, 128, 128, 64, 128, 64}; // 448 + 128 = 576 crosses 512 B cmd boundary!
                cur_a = cmd_a[0];
                for (int s = 0; s < 6; s++) begin
                  logic [63:0] dq [$]; dq.delete();
                  for (int b = 0; b < sizes[s]/8; b++) dq.push_back(c_map[cur_a + 8*b]);
                  issue_axi_burst(cur_a[31:0], sizes[s]/8, dq);
                  cur_a += sizes[s];
                end
              end
              @(negedge aclk); obs_write_c_active = 1'b0;
            end else if (inject_mode == "reorder_cmd") begin
              int order [2];
              int c, nb;
              order = '{1, 0};
              @(negedge aclk);
              obs_tile_idx = cmd_t[0]; obs_write_c_active = 1'b1;
              obs_emit_start = 1; obs_emit_slot = cmd_py[0][0];
              obs_emit_nt = kv["nt"][2:0] - 3'd1; obs_emit_tile = cmd_t[0];
              @(posedge aclk); @(negedge aclk); obs_emit_start = 0;
              for (int k = 0; k < 2 && k < cmd_a.size(); k++) begin
                c = order[k];
                @(negedge aclk);
                obs_tile_idx = cmd_t[c]; obs_cmd_valid = 1; obs_cmd_tile = cmd_t[c];
                obs_cmd_addr = cmd_a[c]; obs_cmd_bytes = cmd_b[c];
                @(posedge aclk); @(negedge aclk); obs_cmd_valid = 0;
                for (int off = 0; off < cmd_b[c]; off += 128) begin
                  logic [63:0] dq [$]; dq.delete();
                  nb = ((cmd_b[c] - off) > 128) ? 16 : ((cmd_b[c] - off) / 8);
                  for (int b = 0; b < nb; b++) dq.push_back(c_map[cmd_a[c] + off + 8*b]);
                  issue_axi_burst(cmd_a[c] + off, nb, dq);
                end
              end
              @(negedge aclk); obs_write_c_active = 1'b0;
            end else begin
              int nb, last_py;
              last_py = -1;
              for (int c = 0; c < cmd_a.size(); c++) begin
                if (int'(cmd_py[c]) != last_py) begin
                  if (inject_mode != "drop_emit" && inject_mode != "no_peak2") begin
                    @(negedge aclk);
                    obs_tile_idx = cmd_t[c];
                    obs_write_c_active = (inject_mode == "wr_outside_write_c") ? 1'b0 : 1'b1;
                    obs_emit_start = 1'b1; obs_emit_slot = cmd_py[c][0];
                    obs_emit_nt = kv["nt"][2:0] - 3'd1; obs_emit_tile = cmd_t[c];
                    @(posedge aclk); @(negedge aclk); obs_emit_start = 1'b0;
                  end
                  last_py = int'(cmd_py[c]);
                end
                if (inject_mode != "drop_emit") begin
                  @(negedge aclk);
                  obs_tile_idx = cmd_t[c];
                  obs_write_c_active = (inject_mode == "wr_outside_write_c") ? 1'b0 : 1'b1;
                  obs_cmd_valid = 1'b1; obs_cmd_tile = cmd_t[c];
                  obs_cmd_addr = cmd_a[c]; obs_cmd_bytes = cmd_b[c];
                  @(posedge aclk); @(negedge aclk); obs_cmd_valid = 1'b0;
                end
                for (int off = 0; off < cmd_b[c]; off += 128) begin
                  logic [63:0] dq [$]; dq.delete();
                  nb = ((cmd_b[c] - off) > 128) ? 16 : ((cmd_b[c] - off) / 8);
                  for (int b = 0; b < nb; b++) dq.push_back(c_map[cmd_a[c] + off + 8*b]);
                  issue_axi_burst(cmd_a[c] + off, nb, dq);
                end
              end
              @(negedge aclk); obs_write_c_active = 1'b0;
            end
          end else begin
            // Non-PK job (e.g. pk_off_fixed_mnist_ref): write C span in 64 B (8-beat) tile bursts
            int total_b;
            @(negedge aclk); peer_phase = 2'd3;
            total_b = (inject_mode == "short_mnist") ? (kv["exp_c_bytes"][31:0] - 64) : kv["exp_c_bytes"][31:0];
            for (int off = 0; off < total_b; off += 64) begin
              logic [63:0] dq [$]; dq.delete();
              for (int b = 0; b < 8; b++) begin
                logic [63:0] wv;
                wv = c_map[kv["c_base"] + off + 8*b];
                if (inject_mode == "corrupt_mnist" && off == 0 && b == 0) wv[7:0] = wv[7:0] ^ 8'h01;
                dq.push_back(wv);
              end
              issue_axi_burst(kv["c_base"][31:0] + off, 8, dq);
            end
          end
        end

        @(negedge aclk);
        peer_phase = 2'd0;
        obs_done_pulse = 1;
        r_act_idx <= kv["exp_actions"][31:0];
        r_act_cnt <= kv["exp_actions"][31:0];
        r_last_wr <= (inject_mode == "disconn_wr_pend") ? 32'd1 : wr_pend_cnt;
        r_status  <= 32'd2;
        r_irq_st  <= 32'd1;
        @(posedge aclk); @(negedge aclk); obs_done_pulse = 0;
      end
    end
  end
endmodule
