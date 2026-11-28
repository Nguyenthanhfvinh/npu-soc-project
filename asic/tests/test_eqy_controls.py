"""Require PDR to accept correct state recoding and return real counterexamples."""
from pathlib import Path
import os
import json
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from prove_eqy import PREFIX,strategy
from eqy_boundaries import select_boundaries,match_rules,frontend_tail
import test_equivalence_controls as control_models


@unittest.skipUnless(os.name!='nt' and (PREFIX/'bin/eqy').is_file(),'Requires pinned EQY/SBY/PDR')
class EqyControls(unittest.TestCase):
    def check_model(self,text,passed,amend=False,constant_mismatch=False):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);source=folder/'control.v';source.write_text(text)
            for side in ('gold','gate'):
                recipe=[f'read_verilog {source}',f'prep -top {side}',f'rename {side} tiny']
                recipe+=frontend_tail(folder/(side+'.json'),folder/(side+'.il'))
                prepared=subprocess.run(['/usr/bin/yosys','-Q','-T','-p','; '.join(recipe)],
                                        capture_output=True,text=True,timeout=30)
                self.assertEqual(prepared.returncode,0,prepared.stdout+prepared.stderr)
            boundaries=select_boundaries(json.loads((folder/'gold.json').read_text()),
                                         json.loads((folder/'gate.json').read_text()),'tiny')
            config=folder/'control.eqy'
            config.write_text(f'[gold]\nread_rtlil {folder/"gold.il"}\n'
                f'[gate]\nread_rtlil {folder/"gate.il"}\n'+match_rules(boundaries,'tiny')+strategy(amend))
            env=dict(os.environ,PATH=str(PREFIX/'bin')+os.pathsep+os.environ['PATH'])
            work=folder/'proof'
            result=subprocess.run([str(PREFIX/'bin/eqy'),'--abc','/usr/bin/yosys-abc','-j','1','-d',str(work),str(config)],
                                  env=env,capture_output=True,text=True,timeout=60)
            if passed:
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                self.assertTrue((work/'PASS').is_file())
            elif constant_mismatch:
                # Yosys 0.52 witness conversion cannot export the empty-input
                # ABC counterexample. Require the native frame-0 assertion and
                # CEX, plus fail-closed EQY, instead of pretending a VCD exists.
                self.assertNotEqual(result.returncode,0)
                self.assertFalse((work/'PASS').exists())
                engine_logs=list(work.rglob('engine_0/logfile.txt'))
                self.assertTrue(any('was asserted in frame 0.' in p.read_text() for p in engine_logs))
                self.assertTrue(any(p.stat().st_size>0 for p in work.rglob('trace.aiw')))
                for side,bit in (('gold','0'),('gate','1')):
                    model=json.loads((folder/(side+'.json')).read_text())
                    self.assertEqual(model['modules']['tiny']['ports']['o']['bits'],[bit])
            else:
                self.assertEqual(result.returncode,2,result.stdout+result.stderr)
                self.assertTrue((work/'FAIL').is_file())
                self.assertTrue(list(work.rglob('trace.vcd')),'Real failing trace is required')

    def test_accepts_equivalent_reencoded_state(self):
        self.check_model(control_models.EquivalenceControls().encoded_chain('n0'),True,amend=True)

    def test_amended_partitions_reject_corrupted_recoding(self):
        self.check_model(control_models.EquivalenceControls().encoded_chain('~n0'),False,amend=True)

    def test_state_boundaries_preserve_correlated_recoding(self):
        self.check_model(control_models.EquivalenceControls().encoded_chain('n0'),True)

    def test_rejects_corrupted_next_state_with_trace(self):
        self.check_model(control_models.EquivalenceControls().encoded_chain('~n0'),False)

    def test_rejects_corrupted_reset_with_trace(self):
        self.check_model(control_models.EquivalenceControls().encoded_chain('n0').replace('n1<=1','n1<=0'),False)

    def test_rejects_combinational_inversion_with_trace(self):
        self.check_model('module gold(input d,output o);assign o=d;endmodule\n'
                         'module gate(input d,output o);assign o=~d;endmodule\n',False)

    def test_accepts_matching_constant_output(self):
        self.check_model('module gold(output o);assign o=0;endmodule\n'
                         'module gate(output o);assign o=0;endmodule\n',True)

    def test_rejects_corrupted_constant_output_with_native_counterexample(self):
        self.check_model('module gold(output o);assign o=0;endmodule\n'
                         'module gate(output o);assign o=1;endmodule\n',False,constant_mismatch=True)

    def array_words(self, next_word):
        model = r'''module @TOP@(input clk,rst_n,d,output o);
reg \memory[0] , \memory[1] ;
always @(posedge clk or negedge rst_n)
if (!rst_n) begin \memory[0] <=0; \memory[1] <=0; end
else begin \memory[0] <=d; \memory[1] <=@NEXT@; end
assign o=\memory[0] ^ \memory[1] ; endmodule
'''
        return (model.replace('@TOP@','gold').replace('@NEXT@',r'\memory[0] ')+
                model.replace('@TOP@','gate').replace('@NEXT@',next_word))

    def test_accepts_separately_proved_array_words(self):
        self.check_model(self.array_words(r'\memory[0] '),True)

    def test_rejects_corrupted_array_word_with_trace(self):
        self.check_model(self.array_words(r'~\memory[0] '),False)

    def nested_reset(self,reset):
        model='''module @TOP@(input clk,rst_n,d,output a,b,output reg o);
reg [1:0] @STATE@;
always @(posedge clk or negedge rst_n)
if (!rst_n) @STATE@<=0;else @STATE@<={@STATE@[0],1'b1};
wire rsta=@STATE@[1],rstb=@STATE@[1];
assign a=rsta;assign b=rstb;
wire local_reset=@RESET@;
always @(posedge clk or negedge local_reset) if(!local_reset) o<=0;else o<=d;
endmodule
'''
        return (model.replace('@TOP@','gold').replace('@STATE@','release_gold').replace('@RESET@','rsta')+
                model.replace('@TOP@','gate').replace('@STATE@','release_gate').replace('@RESET@',reset))

    def test_preserves_aliased_outputs_and_nested_reset(self):
        self.check_model(self.nested_reset('rstb'),True)

    def test_rejects_corrupted_nested_reset_with_trace(self):
        self.check_model(self.nested_reset('rstb && d'),False)

    def registered_gate_alias(self,next_value):
        return '''module gold(input clk,rst_n,d,output owner,output reg z);
reg [1:0] q; always @(posedge clk or negedge rst_n)
if (!rst_n) q<=0;else q<={q[0],d};
assign owner=(q==2)||(q==3);
always @(posedge clk or negedge rst_n) if(!rst_n) z<=0;else z<=q[1];
endmodule
module gate(input clk,rst_n,d,output owner,output reg z);
reg [1:0] q; always @(posedge clk or negedge rst_n)
if (!rst_n) q<=0;else q<={q[0],d};
assign owner=q[1];
always @(posedge clk or negedge rst_n) if(!rst_n) z<=0;else z<='''+next_value+''';
endmodule
'''

    def test_accepts_state_decode_with_registered_gate_alias(self):
        self.check_model(self.registered_gate_alias('owner'),True)

    def test_rejects_corrupted_registered_gate_alias(self):
        self.check_model(self.registered_gate_alias('~owner'),False)


    def input_dependent_decode(self,next_value):
        return """module gold(input clk,rst_n,d,req,output owner,output reg z);
reg q; always @(posedge clk or negedge rst_n) if(!rst_n) q<=0;else q<=d;
assign owner=q ? req : 1'b0;
always @(posedge clk or negedge rst_n) if(!rst_n) z<=0;else z<=q & req;
endmodule
module gate(input clk,rst_n,d,req,output owner,output reg z);
reg q; always @(posedge clk or negedge rst_n) if(!rst_n) q<=0;else q<=d;
assign owner=q & req;
always @(posedge clk or negedge rst_n) if(!rst_n) z<=0;else z<="""+next_value+""";
endmodule
"""

    def test_preserves_input_dependent_control_decode(self):
        self.check_model(self.input_dependent_decode('owner'),True)

    def test_rejects_corrupted_input_dependent_decode(self):
        self.check_model(self.input_dependent_decode('~owner'),False)


if __name__=='__main__':unittest.main()
