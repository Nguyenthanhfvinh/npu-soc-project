"""Source-extracted validation equivalence; no replacement CSR implementation."""
from datetime import datetime,timezone
from pathlib import Path
import argparse,hashlib,json,subprocess
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'reports/csr_width_20261021'
OLD=ROOT/'tools/csr_width/reference/npu_csr_original.sv';NEW=ROOT/'p4/rtl/npu_csr.sv'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
def extract(path,name,widths):
 text=path.read_text();decl=text[text.index(' localparam'):text.index(' assign offset=')]
 decl=decl.replace('logic [31:0] cfg_q[0:8],cfg_d[0:8];','wire [31:0] cfg_q[0:8];')
 first=text.index(' always_comb begin');start=text.index(' always_comb begin',first+1)
 end=text.index(' always_comb begin',start+1);block=text[start:end]
 count="tiles*(3*chunks+2)" if path==OLD else 'action_total'
 return f'''module {name} (
 input wire [{widths[0]-1}:0] m,input wire [{widths[1]-1}:0] n,input wire [{widths[2]-1}:0] k,
 input wire [63:0] a,b,c,input wire [6:0] dma_addr_bits_i,
 input wire [191:0] ram_first_i,ram_last_i,input wire [2:0] ram_region_valid_i,
 output wire [31:0] code,actions);
 {decl}
 assign cfg_q[0]=a[31:0];assign cfg_q[1]=a[63:32];
 assign cfg_q[2]=b[31:0];assign cfg_q[3]=b[63:32];
 assign cfg_q[4]=c[31:0];assign cfg_q[5]=c[63:32];
 assign cfg_q[6]=32'(m);assign cfg_q[7]=32'(n);assign cfg_q[8]=32'(k);
 {block}
 assign code=validation_error;
 assign actions=validation_error==0?32'({count}):32'b0;
 endmodule
'''
def proof(name,widths,invalid):
 harness=extract(OLD,'gold',widths)+extract(NEW,'narrow',widths)
 ports=f'''input wire [{widths[0]-1}:0] m,input wire [{widths[1]-1}:0] n,input wire [{widths[2]-1}:0] k,
 input wire [63:0] a,b,c,input wire [6:0] dma_addr_bits_i,
 input wire [191:0] ram_first_i,ram_last_i,input wire [2:0] ram_region_valid_i'''
 harness+='module csr_validation_equiv ('+ports+');\nwire [31:0] g_code,g_actions,n_code,n_actions;\n'
 common='.m(m),.n(n),.k(k),.a(a),.b(b),.c(c),.dma_addr_bits_i(dma_addr_bits_i),.ram_first_i(ram_first_i),.ram_last_i(ram_last_i),.ram_region_valid_i(ram_region_valid_i)'
 harness+='gold g('+common+',.code(g_code),.actions(g_actions));\n'
 harness+='narrow n1('+common+',.code(n_code),.actions(n_actions));\n'
 if invalid:
  harness+='always @* if(m==0 || m>1024 || n==0 || n>256 || k==0 || k>4096) begin assert(g_code==1);assert(n_code==1);assert(g_actions==0);assert(n_actions==0);end\n'
 else:
  harness+='always @* begin assume(m!=0 && m<=1024 && n!=0 && n<=256 && k!=0 && k<=4096);assert(g_code==n_code);assert(g_actions==n_actions);end\n'
 harness+='endmodule\n'
 sv=OUT/(name+'.sv');sv.write_text(harness)
 ys=OUT/(name+'.ys');ys.write_text('read_verilog -formal -sv '+str(sv)+'\nprep -top csr_validation_equiv -flatten\nchformal -lower\nopt -full\nwreduce\nopt -full\ntechmap\nopt -full\nsat -set-assumes -prove-asserts -verify -timeout 120 -show-inputs\n')
 started=now();r=subprocess.run(['yosys','-Q','-T','-s',str(ys)],capture_output=True,text=True,timeout=240)
 log=OUT/(name+'.txt');log.write_text(r.stdout+r.stderr)
 success=r.returncode==0 and 'SUCCESS' in r.stdout
 return dict(status='PASS' if success else 'INCONCLUSIVE_OR_FAIL',started_utc=started,finished_utc=now(),
  returncode=r.returncode,log=log.relative_to(ROOT).as_posix(),log_sha256=sha(log),
  harness_sha256=sha(sv),scope='All raw 32-bit invalid dimensions, arbitrary address/allowlist/width' if invalid else
  'All in-range dimensions, arbitrary uint64 A/B/C, DMA widths 0..127, and all three RAM regions; exact validation code and accepted action count')
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--invalid-only',action='store_true',help='Required dimension-priority proof; omit optional monolithic in-range experiment')
 args=parser.parse_args()
 results={}
 selected=[('validation_invalid',(32,32,32),True)] if args.invalid_only else [('validation_in_range',(11,9,13),False),('validation_invalid',(32,32,32),True)]
 for name,widths,invalid in selected:
  print('Prove',name,flush=True);results[name]=proof(name,widths,invalid);print(results[name]['status'],flush=True)
 result=dict(status='PASS' if all(r['status']=='PASS' for r in results.values()) else 'INCONCLUSIVE_OR_FAIL',
  proofs=results,inputs={p.relative_to(ROOT).as_posix():sha(p) for p in (OLD,NEW,Path(__file__))})
 (OUT/('formal_invalid_verification.json' if args.invalid_only else 'formal_verification.json')).write_text(json.dumps(result,indent=2)+'\n')
 if result['status']!='PASS':raise SystemExit('Validation proof did not close; inspect logs, do not claim formal PASS')
