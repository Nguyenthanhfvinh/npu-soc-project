"""Exercise the cleanup guard against a real OpenDB net, including corruption."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import HERE, LIB
from physical import empty_ground_cleanup_tcl, tool_env

BINARY = HERE/'toolchain/openroad/usr/bin/openroad'


@unittest.skipUnless(sys.platform != 'win32' and BINARY.is_file(), 'Requires native OpenROAD')
class EmptyGroundControls(unittest.TestCase):
    def inspect_net(self, setup, expected_present):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            netlist = folder/'tiny.v'
            netlist.write_text('module tiny(input a, output y); BUF_X1 b (.A(a), .Z(y)); endmodule\n')
            script = folder/'inspect.tcl'
            lines = [f'read_liberty {LIB}',
                f'read_lef {HERE}/platform/nangate45/lef/NangateOpenCellLibrary.tech.lef',
                f'read_lef {HERE}/platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef',
                f'read_verilog {netlist}', 'link_design tiny',
                'set block [ord::get_db_block]', *setup,
                empty_ground_cleanup_tcl(),
                'set after [$block findNet zero_]',
                ('if {$after == "NULL"} {error "Unexpected deletion"}' if expected_present else
                 'if {$after != "NULL"} {error "Empty net still present"}'),
                'puts "GUARD_TEST_PASS"', 'exit']
            script.write_text('\n'.join(lines)+'\n')
            return subprocess.run([str(BINARY), '-exit', str(script)], env=tool_env(),
                                  capture_output=True, text=True, timeout=30)

    def test_empty_ground_is_removed(self):
        result = self.inspect_net(['set empty [odb::dbNet_create $block zero_]',
                                   '$empty setSigType GROUND'], False)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertIn('REMOVING_ONLY_EMPTY_GROUND_NET', result.stdout)
        self.assertIn('GUARD_TEST_PASS', result.stdout)

    def test_missing_ground_is_a_noop(self):
        result = self.inspect_net([], False)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertIn('GUARD_TEST_PASS', result.stdout)

    def test_connected_ground_is_rejected(self):
        result = self.inspect_net(['set empty [odb::dbNet_create $block zero_]',
            '$empty setSigType GROUND', '[[$block findInst b] findITerm A] connect $empty'], True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Refusing to remove connected/nonempty zero_', result.stdout+result.stderr)

    def test_signal_net_is_rejected(self):
        result = self.inspect_net(['set empty [odb::dbNet_create $block zero_]'], True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Refusing to remove connected/nonempty zero_', result.stdout+result.stderr)

    def test_ground_with_wire_is_rejected(self):
        result = self.inspect_net(['set empty [odb::dbNet_create $block zero_]',
            '$empty setSigType GROUND', 'odb::dbWire_create $empty'], True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Refusing to remove connected/nonempty zero_', result.stdout+result.stderr)


if __name__ == '__main__':
    unittest.main()
