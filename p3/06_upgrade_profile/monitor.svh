// Included in a scratch copy of the qualification AXI memory model.
wire measure = dut.u_impl.hw_measuring_q;
wire ar_a = m_araddr < B_BASE;
wire read_a = m_arvalid && m_arready ? ar_a : previous_a;
bit previous_a;
int rd_a, rd_b, ol_a, ol_b, bytes_a, bytes_b, bytes_c, collect;
int window_a, window_b, window_c;
wire [2:0] action = dut.u_impl.u_npu_wrapper.core.mon_kind_o;
int tm_r_bus, tm_w_bus, tm_w_payload, tm_owner;
always @(posedge aclk) begin
  if (dut.u_impl.job_start_w) begin
    rd_a = 0; rd_b = 0; ol_a = 0; ol_b = 0;
    bytes_a = 0; bytes_b = 0; bytes_c = 0; collect = 0;
    window_a = 0; window_b = 0; window_c = 0;
  end
  if (measure) begin
    case (action)
      0: window_a++;
      1: window_b++;
      4: window_c++;
      default: ;
    endcase
    if (m_arvalid && m_arready) begin
      previous_a <= ar_a;
      if (ar_a) bytes_a += 8 * (int'(m_arlen) + 1);
      else bytes_b += 8 * (int'(m_arlen) + 1);
    end
    if (dut.u_impl.rd_pend_w) begin
      if (read_a) begin
        rd_a++;
        if (dut.u_impl.comp_active_w) ol_a++;
      end else begin
        rd_b++;
        if (dut.u_impl.comp_active_w) ol_b++;
      end
    end
    if (m_wvalid && m_wready) bytes_c += $countones(m_wstrb);
    if (dut.u_impl.u_npu_wrapper.core.collector.active_q ||
        dut.u_impl.u_npu_wrapper.core.collector.draining_q) collect++;
  end
  if (dut.u_impl.tm_owner_q) begin
    tm_owner++;
    if (m_rvalid && m_rready) tm_r_bus += 8;
    if (m_wvalid && m_wready) begin
      tm_w_bus += 8;
      tm_w_payload += $countones(m_wstrb);
    end
  end
end

task automatic print_profile(input string name);
  if (rd_a + rd_b != dut.u_impl.last_rd_q || ol_a + ol_b != dut.u_impl.last_ovl_q)
    $fatal(1, "Read classification disagrees with counters");
  $display("PROFILE %s %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
    name, dut.u_impl.last_tot_q, rd_a, rd_b, dut.u_impl.last_comp_q,
    ol_a, ol_b, collect, dut.u_impl.last_wr_q, bytes_a, bytes_b, bytes_c,
    window_a, window_b, window_c);
endtask

// Each descriptor contains the 10 source and 10 destination register values.
task automatic tme_profile(input string path);
  string name, input_file, descriptor_file;
  int manifest, descriptors, bytes, fd, jobs, span, val, elapsed, count;
  logic [31:0] st;
  manifest = $fopen(path, "r");
  if (!manifest) $fatal(1, "Missing TME manifest");
  while ($fscanf(manifest, "%s %s %s %d %d", name, input_file, descriptor_file, bytes, span) == 5) begin
    fd = $fopen(input_file, "rb");
    if (!fd || $fread(ddr, fd, 0, bytes) != bytes) $fatal(1, "Missing source tensor");
    $fclose(fd);
    for (int i=0; i<span+128; i++) ddr[B_BASE-DDR_BASE+i] = i<span ? 0 : 8'had;
    descriptors = $fopen(descriptor_file, "r");
    if (!descriptors) $fatal(1, "Missing descriptors");
    jobs = 0; elapsed = 0;
    tm_owner = 0; tm_r_bus = 0; tm_w_bus = 0; tm_w_payload = 0;
    while ($fscanf(descriptors, "%h", val) == 1) begin
      for (int i=0; i<20; i++) begin
        if (i && $fscanf(descriptors, "%h", val) != 1) $fatal(1, "Short descriptor");
        axil_write(16'((i<10 ? 'h2120 : 'h2150-40)+4*i), val);
      end
      axil_write(16'h2104,1);
      count = 0;
      do begin
        axil_read(16'h2108,st);
        if (++count > 100000) $fatal(1, "TME timeout");
      end while (st[0]);
      if (st[2:1]!=1) $fatal(1, "TME status %h", st);
      axil_read(16'h210c,st);
      elapsed += st;
      axil_write(16'h2108,6);
      jobs++;
    end
    $fclose(descriptors);
    fd = $fopen({name,".hex"}, "w");
    for (int i=0; i<span; i++) $fwrite(fd,"%02x",ddr[B_BASE-DDR_BASE+i]);
    $fclose(fd);
    for (int i=0; i<128; i++)
      if (ddr[B_BASE-DDR_BASE+span+i] !== 8'had) $fatal(1, "TME guard");
    $display("TME %s %0d %0d %0d %0d %0d %0d", name, jobs, elapsed, tm_owner, tm_r_bus, tm_w_bus, tm_w_payload);
  end
  $fclose(manifest);
endtask
