"""The selected proof recipe must accept a match and reject corrupted logic."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prove_equivalence import partition_tcl


@unittest.skipUnless(shutil.which('yosys'), 'Requires the native Yosys toolchain')
class EquivalenceControls(unittest.TestCase):
    def run_proof(self, next_value, next_r='~d'):
        return self.run_source('''module gold(input clk, rst_n, d, output reg q, r);
always @(posedge clk or negedge rst_n) if (!rst_n) begin q<=0; r<=0; end else begin q<=d; r<=~d; end
endmodule
module gate(input clk, rst_n, d, output reg q, r);
always @(posedge clk or negedge rst_n) if (!rst_n) begin q<=0; r<=0; end else begin q<=''' + next_value + '''; r<=''' + next_r + '''; end
endmodule
''')

    def run_source(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            source = path / 'control.v'
            source.write_text(text)
            partitions = path / 'partitions.tcl'
            partitions.write_text(partition_tcl(path / 'points.txt', batch_size=1))
            script = path / 'control.ys'
            script.write_text('\n'.join([
                'read_verilog ' + str(source), 'proc', 'async2sync',
                'equiv_make gold gate equiv', 'hierarchy -top equiv',
                'equiv_struct', 'tcl ' + str(partitions), 'select *', 'equiv_status -assert'
            ]))
            return subprocess.run(['yosys', '-Q', '-T', '-s', str(script)],
                                  capture_output=True, text=True, timeout=30)

    def test_accepts_identical_sequential_logic(self):
        result = self.run_proof('d')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Equivalence successfully proven!', result.stdout)

    def test_rejects_inverted_next_state(self):
        result = self.run_proof('~d')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('unproven', result.stdout + result.stderr)

    def test_rejects_corruption_of_the_other_partition(self):
        result = self.run_proof('d', 'd')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('unproven', result.stdout + result.stderr)

    def test_rejects_empty_or_oversized_partition(self):
        for size in (0, 1025):
            with self.subTest(size=size), self.assertRaises(ValueError):
                partition_tcl(Path('points.txt'), batch_size=size)

    def encoded_chain(self, expression='~n0'):
        return '''module gold(input clk, rst_n, d, output o);
reg q0,q1; always @(posedge clk or negedge rst_n)
if (!rst_n) begin q0<=0; q1<=0; end else begin q0<=d; q1<=q0; end
assign o=q0^q1; endmodule
module gate(input clk, rst_n, d, output o);
reg n0,n1; wire q0=~n0; wire q1=~n1;
always @(posedge clk or negedge rst_n)
if (!rst_n) begin n0<=1; n1<=1; end else begin n0<=~d; n1<='''+expression+'''; end
assign o=q0^q1; endmodule'''

    def test_accepts_equivalent_reencoded_state_chain(self):
        # n1 must retain the inverse of q1, hence copy n0.
        result=self.run_source(self.encoded_chain('n0'))
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_rejects_corruption_in_reencoded_state_chain(self):
        result=self.run_source(self.encoded_chain('~n0'))
        self.assertNotEqual(result.returncode,0)


if __name__ == '__main__':
    unittest.main()
