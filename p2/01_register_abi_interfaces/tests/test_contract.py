from dataclasses import replace
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from csr_reference import CSRController, SPEC, p104 as p
from generate_abi import load_schema, render
from stage_interface import describe, KINDS
from controller_ddr_integration import ControllerDDRRunner


class ContractTests(unittest.TestCase):
    def test_generated_bytes_and_cli_check(self):
        for name, content in render(load_schema()).items():
            self.assertEqual((HERE / name).read_bytes(), content.encode('utf-8'), name)
        subprocess.run([sys.executable, str(HERE / 'generate_abi.py'), '--check'],
                       check=True, capture_output=True, text=True)

    def test_retained_p104_offsets_limits_and_error_codes(self):
        for reg in SPEC['registers']:
            old = getattr(p, 'REG_' + reg['name'], None)
            if old is not None:
                self.assertEqual(old, reg['offset'])
        for name, value in SPEC['limits'].items():
            self.assertEqual(getattr(p, 'MAX_' + name), value)
        for code in p.ErrorCode:
            self.assertEqual(SPEC['errors'][code.name], int(code))
        by_name = {r['name']: r for r in SPEC['registers']}
        for reg, fields in {
            'CONTROL': {'START': p.CTRL_START, 'SOFT_RESET': p.CTRL_SOFT_RESET},
            'STATUS': {'BUSY': p.STATUS_BUSY, 'DONE': p.STATUS_DONE, 'ERROR': p.STATUS_ERROR,
                       'QUIESCE': p.STATUS_QUIESCE, 'IDLE': p.STATUS_IDLE},
            'IRQ_ENABLE': {'DONE': p.IRQ_DONE, 'ERROR': p.IRQ_ERROR},
            'IRQ_STATUS': {'DONE': p.IRQ_DONE, 'ERROR': p.IRQ_ERROR},
            'REJECT_STATUS': {'BUSY_START': p.REJECT_BUSY_START},
        }.items():
            self.assertEqual({name: 1 << bit for name, bit in by_name[reg]['fields'].items()}, fields)
        self.assertEqual(SPEC['abi_version'], by_name['ABI_VERSION']['reset'])
        for name, value in SPEC['limits'].items():
            self.assertEqual(by_name['MAX_' + name]['reset'], value)

    def test_exact_action_cap_and_counter_representability(self):
        c = CSRController(dma_regions=((0, 1 << 32),))
        cfg = p.JobConfig(128, 256, 2688, 0x100000, 0x2000000, 0x4000000)
        p.program(c, cfg)
        c.write(p.REG_CONTROL, 1)
        self.assertEqual(c.read(p.REG_ACTION_COUNT), 65536)
        c.run_until_done()
        self.assertEqual(c.read(p.REG_ACTION_INDEX), 65536)
        c.write(p.REG_IRQ_STATUS, 1)
        p.program(c, replace(cfg, k=2689))
        c.write(p.REG_CONTROL, 1)
        self.assertEqual(c.error_code, p.ErrorCode.BAD_DIM)
        self.assertEqual(c.job_count, 1)

    def test_stage_payload_tail_masks_and_accumulator_clear(self):
        cfg = p.JobConfig(17, 19, 65, 0x100000, 0x400000, 0x700000)
        commands = [describe(a, cfg, 7) for a in p.job_actions(cfg)]
        self.assertEqual(len(commands), 9 * 8)
        self.assertEqual(sum(c.clear_acc for c in commands), 9)
        last = commands[-1]
        self.assertEqual((last.kind, last.tile, last.chunk, last.addr, last.byte_count),
                         (KINDS['WRITE_C'], 8, 0, cfg.c_base + 8 * 256, 256))
        self.assertEqual((last.m_valid, last.n_valid, last.k_valid), (1, 3, 0))
        tail = commands[-4]  # final tile, READ_B of final K chunk
        self.assertEqual((tail.job_id, tail.k_valid, tail.last_k, tail.clear_acc), (7, 1, True, False))
        for cmd in commands:
            for name, bits in (('kind', 3), ('job_id', 32), ('tile', 32), ('chunk', 32),
                               ('addr', 64), ('byte_count', 16), ('m_valid', 4), ('n_valid', 4), ('k_valid', 7)):
                self.assertLess(getattr(cmd, name), 1 << bits)

    def test_stage_payload_rejects_corrupted_action(self):
        cfg = p.JobConfig(1, 1, 1, 0x100000, 0x400000, 0x700000)
        action = p.job_actions(cfg)[0]
        for change in ({'addr': action.addr + 8}, {'size': 8}, {'chunk': -1},
                       {'tile': 1}, {'kind': 'BAD'}, {'tile': False}):
            with self.assertRaises(ValueError):
                describe(replace(action, **change), cfg, 1)
        with self.assertRaises(ValueError):
            describe(action, cfg, 1 << 32)

    def test_installed_p103_ddr_and_cnn_with_p2_controller(self):
        for m, n, k in ((1, 10, 1352), (17, 19, 65), (676, 8, 9)):
            with self.subTest(shape=(m, n, k)):
                a = [[(i * 7 + t * 11) % 19 - 9 for t in range(k)] for i in range(m)]
                b = [[(t * 13 + j * 5) % 17 - 8 for j in range(n)] for t in range(k)]
                ctrl = CSRController(dma_regions=((0x100000, 0x800000),))
                runner = ControllerDDRRunner(a, b, controller=ctrl)
                self.assertEqual(runner.run(), runner.golden)
                self.assertEqual(ctrl.phase, p.Phase.DONE)

    def test_fault_and_soft_reset_reuse_installed_ddr_bridge(self):
        for fault, reset in ((True, False), (False, True)):
            ctrl = CSRController(dma_regions=((0x100000, 0x800000),))
            runner = ControllerDDRRunner([[1, 2]], [[3], [4]], controller=ctrl)
            runner.step(fail=fault, reset=reset)
            self.assertEqual(ctrl.phase, p.Phase.ERROR if fault else p.Phase.IDLE)
            self.assertEqual(runner.memory.write_log, [])
            self.assertFalse(ctrl.irq_status & p.IRQ_DONE)

    @unittest.skipUnless(shutil.which('gcc'), 'GCC required for host C11 header smoke test')
    def test_c11_header_compiles_and_mmio_helpers_work_on_host_array(self):
        with tempfile.TemporaryDirectory(prefix='npu-p201-') as tmp:
            binary = Path(tmp) / 'header_smoke.exe'
            subprocess.run([shutil.which('gcc'), '-std=c11', '-Wall', '-Wextra', '-Werror',
                            '-pedantic', '-I', str(HERE / 'include'), str(HERE / 'tests/header_smoke.c'),
                            '-o', str(binary)], check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)


if __name__ == '__main__':
    unittest.main()
