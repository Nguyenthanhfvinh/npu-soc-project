"""Replay the final harness with locally installed AXI protocol checker IP."""

import argparse
import json
from pathlib import Path
import re
import shutil

import run_dv
import run_r5
import run_subsystem as subsystem

ACTIVE = """AWID AWADDR AWLEN AWSIZE AWBURST AWLOCK AWCACHE AWPROT AWQOS AWVALID AWREADY
 WLAST WDATA WSTRB WVALID WREADY BID BRESP BVALID BREADY
 ARID ARADDR ARLEN ARSIZE ARBURST ARLOCK ARCACHE ARPROT ARQOS ARVALID ARREADY
 RID RLAST RDATA RRESP RVALID RREADY""".split()


def checker_text(module, lite):
    prefix = "lite" if lite else "hp"
    if lite:
        names = {p: "s_" + p.lower() for p in ACTIVE
                 if p.endswith(("VALID","READY","DATA","ADDR","RESP","STRB"))}
        names.update(AWSIZE="3'd2", ARSIZE="3'd2", AWBURST="2'd1", ARBURST="2'd1",
                     WLAST="s_wvalid", RLAST="s_rvalid", AWPROT="3'b0", ARPROT="3'b0",
                     AWID="2'b0", ARID="2'b0", BID="2'b0", RID="2'b0",
                     AWLEN="8'b0", ARLEN="8'b0", AWLOCK="1'b0", ARLOCK="1'b0",
                     AWCACHE="4'b0", ARCACHE="4'b0", AWQOS="4'b0", ARQOS="4'b0")
    else:
        names = {p: p.lower() for p in ACTIVE}
    ports = dict(pc_status=f"{prefix}_status", resetn="rstn", ARST_N="rstn", ACLK="clk")
    ports.update(names)
    ports.update(arid_index="arid" if not lite else "2'b0", rid_index="rid" if not lite else "2'b0",
                 awid_index="awid" if not lite else "2'b0", bid_index="bid" if not lite else "2'b0")
    for name in ("rid_mismatch","rcam_overflow","bid_mismatch","wcam_overflow",
                 "AWUSER","ARUSER","WUSER","BUSER","RUSER"):
        ports[name] = "1'b0"
    ports.update(AWREGION="4'b0", ARREGION="4'b0")
    instance = ",\n    ".join(f".{p}({signal})" for p,signal in ports.items())
    return f"""
  wire [159:0] {prefix}_status;
  bit {prefix}_reported = 0;
  {module} #(.C_AXI_ID_WIDTH(2), .C_AXI_ADDR_WIDTH({16 if lite else 32}),
    .C_AXI_DATA_WIDTH({32 if lite else 64}), .C_AXI_PROTOCOL({2 if lite else 0}),
    .C_INDEX_WIDTH(2), .C_NUM_RTHREADS(4), .C_NUM_WTHREADS(4),
    .RecommendOn(0), .RecommendWaitOn(0), .C_PC_MAX_BURST_LENGTH(16))
  {prefix}_checker (
    {instance});
  always @(posedge clk) if (rstn && !{prefix}_reported && |{prefix}_status) begin
    {prefix}_reported <= 1;
    $display("R5_VENDOR_{prefix.upper()} %040h", {prefix}_status);
  end
"""


def run(matrix, out, vendor):
    out.mkdir(parents=True,exist_ok=True)
    text=vendor.read_text(encoding="utf-8")
    modules=re.findall(r"(?m)^module (axi_protocol_checker_v\d+_\d+_\d+_core)\b", text)
    if len(modules)!=1:
        raise ValueError("one local checker core definition required")
    src = (run_dv.DV/"tb/wg_tb_top.sv").read_text(encoding="utf-8")
    top=out/"wg_tb_top.sv"
    body="".join(checker_text(modules[0],lite) for lite in (False,True))
    top.write_text(src.rsplit("endmodule",1)[0]+body+"endmodule\n",encoding="utf-8")
    for c in ("full",run_r5.CAMPAIGN):
        shutil.copytree(matrix/c,out/c,dirs_exist_ok=True)
    original=run_dv.TB
    try:
        run_dv.TB=[*original[:-1],top]
        files=subsystem.simulator_files("questa",1,subsystem.pinned_sources(),out)
        compiled=run_dv.compile_questa(1,[str(vendor),*files],[],out)
    finally:
        run_dv.TB=original
    rows=[]
    if compiled:
        from replay_subsystem import replay
        for campaign,case,args in (("full","cin013",("+LITE_STALLS",)),
                                  (run_r5.CAMPAIGN,"premature_b",("+LITE_STALLS",)),
                                  (run_r5.CAMPAIGN,"unsolicited_r",("+LITE_STALLS",))):
            code,marker,log=replay(out,"questa",1,campaign,1,1,case=case,extra=args,timeout=180)
            events=re.findall(r"R5_VENDOR_(HP|LITE) ([0-9a-f]+)",log,re.I)
            rows.append(dict(case=case,native=code,marker=marker,status=events))
    (out/"results.json").write_text(json.dumps(dict(compiled=compiled,results=rows),indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--vendor-source",type=Path,required=True)
    args=parser.parse_args()
    run(args.matrix.resolve(),args.out.resolve(),args.vendor_source.resolve())
