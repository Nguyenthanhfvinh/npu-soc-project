"""Require PDR to accept correct state recoding and return real counterexamples."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from prove_eqy import PREFIX,strategy
import test_equivalence_controls as control_models


@unittest.skipUnless(os.name!='nt' and (PREFIX/'bin/eqy').is_file(),'Requires pinned EQY/SBY/PDR')
class EqyControls(unittest.TestCase):
    def check_model(self,text,passed,amend=False):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);source=folder/'control.v';source.write_text(text)
            config=folder/'control.eqy'
            config.write_text(f'[gold]\nread_verilog {source}\nprep -top gold\nrename gold tiny\nasync2sync\n'
                f'[gate]\nread_verilog {source}\nprep -top gate\nrename gate tiny\nasync2sync\n'+strategy(amend))
            env=dict(os.environ,PATH=str(PREFIX/'bin')+os.pathsep+os.environ['PATH'])
            work=folder/'proof'
            result=subprocess.run([str(PREFIX/'bin/eqy'),'--abc','/usr/bin/yosys-abc','-j','1','-d',str(work),str(config)],
                                  env=env,capture_output=True,text=True,timeout=60)
            if passed:
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                self.assertTrue((work/'PASS').is_file())
            else:
                self.assertEqual(result.returncode,2,result.stdout+result.stderr)
                self.assertTrue((work/'FAIL').is_file())
                self.assertTrue(list(work.rglob('trace.vcd')),'Real failing trace is required')

    def test_accepts_equivalent_reencoded_state(self):
        self.check_model(control_models.EquivalenceControls().encoded_chain('n0'),True,amend=True)

    def test_amended_partitions_reject_corrupted_recoding(self):
        self.check_model(control_models.EquivalenceControls().encoded_chain('~n0'),False,amend=True)

    def test_auto_partitions_conservatively_reject_uncorrelated_recoding(self):
        # A cut loses correlation to an unmatched inverse state. This is a
        # known false negative, never a successful mapping proof.
        self.check_model(control_models.EquivalenceControls().encoded_chain('n0'),False)

    def test_rejects_corrupted_next_state_with_trace(self):
        self.check_model(control_models.EquivalenceControls().encoded_chain('~n0'),False)

    def test_rejects_corrupted_reset_with_trace(self):
        self.check_model(control_models.EquivalenceControls().encoded_chain('n0').replace('n1<=1','n1<=0'),False)

    def test_rejects_combinational_inversion_with_trace(self):
        self.check_model('module gold(input d,output o);assign o=d;endmodule\n'
                         'module gate(input d,output o);assign o=~d;endmodule\n',False)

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


if __name__=='__main__':unittest.main()
