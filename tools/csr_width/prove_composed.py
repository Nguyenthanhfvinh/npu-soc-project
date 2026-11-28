"""Compositional validation equivalence: SAT quotients/addresses + exhaustive RTL products."""
from datetime import datetime,timezone
from pathlib import Path
import hashlib,json,subprocess
from prove import ROOT,OUT,OLD,NEW,extract
def now():return datetime.now(timezone.utc).isoformat()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(x,msg):
 if not x:raise ValueError(msg)
def run(name,source):
 sv=OUT/(name+'.sv');sv.write_text(source)
 ys=OUT/(name+'.ys');ys.write_text('read_verilog -formal -sv '+str(sv)+'\nprep -top proof -flatten\nchformal -lower\nalumacc\nopt -full\nwreduce\ntechmap\nopt -full\nsat -set-assumes -prove-asserts -verify -timeout 120 -show-inputs\n')
 started=now();r=subprocess.run(['yosys','-Q','-T','-s',str(ys)],capture_output=True,text=True,timeout=240)
 log=OUT/(name+'.txt');log.write_text(r.stdout+r.stderr)
 return dict(status='PASS' if r.returncode==0 and 'SUCCESS' in r.stdout else 'INCONCLUSIVE_OR_FAIL',
  started_utc=started,finished_utc=now(),returncode=r.returncode,log=log.relative_to(ROOT).as_posix(),
  log_sha256=sha(log),harness_sha256=sha(sv))
def quotient():
 # Extract the actual new quotient assignments; old expressions are the
 # original add-before-shift terms from the snapshotted source.
 text=NEW.read_text();assignments='\n'.join(line for line in text.splitlines() if
   any(line.strip().startswith(name+'=') for name in ('m_tiles','n_tiles','chunks')))
 # chunks shares a source line with no other new assignment.
 source='''module proof(input wire [31:0] m,n,k);
 wire [31:0] cfg_q[0:8];assign cfg_q[6]=m;assign cfg_q[7]=n;assign cfg_q[8]=k;
 reg [7:0] m_tiles;reg [5:0] n_tiles;reg [6:0] chunks;
 always @* begin
 '''+assignments+'''
 if(m>=1 && m<=1024) assert(64'(m_tiles)==((64'(m)+7)>>3));
 if(n>=1 && n<=256) assert(64'(n_tiles)==((64'(n)+7)>>3));
 if(k>=1 && k<=4096) assert(64'(chunks)==((64'(k)+63)>>6));
 end
 endmodule
'''
 return run('proof_quotients',source)
def address():
 wrappers=[]
 for path,name in [(OLD,'gold'),(NEW,'narrow')]:
  text=extract(path,name,(32,32,32))
  text=text.replace('input wire [63:0] a,b,c,',
   'input wire [27:0] ab_bytes_cut,input wire [20:0] c_bytes_cut,input wire [19:0] action_cut,input wire [63:0] a,b,c,')
  if path==OLD:
   start=text.index('  tiles=');end=text.index('  allow_a=0',start)
   text=text[:start]+"  alen=64'(ab_bytes_cut);blen=alen;clen=64'(c_bytes_cut);validation_error=0;\n"+text[end:]
   text=text.replace('tiles*(3*chunks+2)>65536',"action_cut>20'd65536")
   text=text.replace("32'(tiles*(3*chunks+2))","32'(action_cut)")
  else:
   start=text.index('  m_tiles=');end=text.index('  ab_last_offset=',start)
   text=text[:start]+'  ab_bytes=ab_bytes_cut;c_bytes=c_bytes_cut;\n'+text[end:]
   text=text.replace("action_total>20'd65536","action_cut>20'd65536")
   text=text.replace("32'(action_total)","32'(action_cut)")
  wrappers.append(text)
 top='''module proof(input wire [27:0] ab_bytes_cut,input wire [20:0] c_bytes_cut,input wire [19:0] action_cut,
 input wire [63:0] a,b,c,input wire [6:0] dma_addr_bits_i,
 input wire [191:0] ram_first_i,ram_last_i,input wire [2:0] ram_region_valid_i);
 wire [31:0] g_code,g_actions,n_code,n_actions;
'''
 common=".m(32'd8),.n(32'd8),.k(32'd64),.ab_bytes_cut(ab_bytes_cut),.c_bytes_cut(c_bytes_cut),.action_cut(action_cut),.a(a),.b(b),.c(c),.dma_addr_bits_i(dma_addr_bits_i),.ram_first_i(ram_first_i),.ram_last_i(ram_last_i),.ram_region_valid_i(ram_region_valid_i)"
 top+='gold g('+common+',.code(g_code),.actions(g_actions));\n'
 top+='narrow n1('+common+',.code(n_code),.actions(n_actions));\n'
 top+='''always @* begin
 assume(ab_bytes_cut>0 && ab_bytes_cut<=28'd134217728 && ab_bytes_cut[8:0]==0);
 assume(c_bytes_cut>0 && c_bytes_cut<=21'd1048576 && c_bytes_cut[7:0]==0);
 assert(g_code==n_code);assert(g_actions==n_actions);
 end
 endmodule
'''
 return run('proof_address_priority','\n'.join(wrappers)+top)
if __name__=='__main__':
 started=now();print('Prove exact quotient mapping for every raw 32-bit dimension',flush=True)
 quotients=quotient();print(quotients['status'],flush=True)
 print('Prove address overflow/overlap/width/allowlist and error priority with arithmetic cuts',flush=True)
 addresses=address();print(addresses['status'],flush=True)
 old_formal=json.loads((OUT/'formal_invalid_verification.json').read_text())
 lockstep=json.loads((OUT/'lockstep_verification.json').read_text())
 need(all(sha(ROOT/p)==h for p,h in lockstep['inputs'].items()),'Exhaustive RTL input changed')
 modes=[]
 for row in lockstep['commands']:
  if 'result' not in row:continue
  result=json.loads((ROOT/row['result']).read_text());need(sha(ROOT/row['result'])==row['result_sha256'],'Exhaustive result drift')
  need(result['status']=='PASS' and result['exhaustive_tile_chunk_triples']==262144,'Exhaustive arithmetic did not finish')
  modes.append(result['optimization'])
 need(sorted(modes)==[0,1],'Both exhaustive modes required')
 invalid=old_formal['proofs']['validation_invalid']
 need(all(sha(ROOT/p)==h for p,h in old_formal['inputs'].items()),'Invalid-dimension proof input changed')
 result=dict(status='PASS' if quotients['status']==addresses['status']==invalid['status']=='PASS' else 'INCONCLUSIVE_OR_FAIL',
  started_utc=started,finished_utc=now(),quotients=quotients,address_priority=addresses,invalid_dimensions=invalid,
  arithmetic=dict(method='Exhaustive actual original/narrow RTL over all 128*32*64 tile/chunk triples in both modes',
   quotient_coverage='SAT proof maps every valid raw dimension to its quotient bucket',
   record='reports/csr_width_20261021/lockstep_verification.json',sha256=sha(OUT/'lockstep_verification.json')),
  scope='Combinational validation equivalence via quotient SAT, exhaustive RTL arithmetic, and address/error SAT. Sequential ABI/latency has finite exact-edge lockstep evidence, not a global sequential formal proof.',
  monolithic_attempt='The initial monolithic in-range SAT timed out after 120 s; it was not counted as PASS.',
  inputs={p.relative_to(ROOT).as_posix():sha(p) for p in (OLD,NEW,Path(__file__),Path(__file__).with_name('prove.py'))})
 (OUT/'composed_verification.json').write_text(json.dumps(result,indent=2)+'\n')
 need(result['status']=='PASS','Composed proof did not close; do not claim equivalence PASS')
