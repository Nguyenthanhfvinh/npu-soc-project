"""A command-local hash cache must observe file edits and unstable reads."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common
from summarize import command_hash_cache, fast_source_inputs


class EvidenceHashCacheTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'evidence'
        self.path.write_bytes(b'old')

    def test_reuses_unchanged_file_without_rehashing(self):
        calls = []
        def hash_file(path):
            calls.append(path)
            return hashlib.sha256(path.read_bytes()).hexdigest()
        cached = command_hash_cache(hash_file)
        self.assertEqual(cached(self.path), cached(self.path))
        self.assertEqual(len(calls), 2 if os.name == 'nt' else 1)

    def test_rehashes_edited_file(self):
        cached = command_hash_cache(lambda p: hashlib.sha256(p.read_bytes()).hexdigest())
        before = cached(self.path)
        self.path.write_bytes(b'new value')
        self.assertNotEqual(cached(self.path), before)

    def test_detects_edit_even_with_restored_mtime(self):
        cached = command_hash_cache(lambda p: hashlib.sha256(p.read_bytes()).hexdigest())
        before = cached(self.path)
        timestamp = self.path.stat()
        self.path.write_bytes(b'new')
        os.utime(self.path, ns=(timestamp.st_atime_ns, timestamp.st_mtime_ns))
        edited = self.path.stat()
        self.assertEqual((edited.st_size, edited.st_mtime_ns), (timestamp.st_size, timestamp.st_mtime_ns))
        self.assertNotEqual(cached(self.path), before)

    def test_refuses_file_changing_during_hash(self):
        def unstable_hash(path):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            path.write_bytes(b'changed during read')
            return digest
        with self.assertRaisesRegex(ValueError, 'changed during evidence hashing'):
            command_hash_cache(unstable_hash)(self.path)


class SourceInventoryTests(unittest.TestCase):
    def test_pruned_inventory_matches_original_for_every_stage(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = [
                'p4/rtl/core.sv', 'p4/README.md', 'p4/archive/old.sv',
                'p4/reports/run.json', 'p4/SHA256SUMS.txt', 'p4/__pycache__/x.pyc',
                'p3/data.bin', 'p3/reports/log', 'platform/cheshire_v0/HAL.c',
                'p2/01_register_abi_interfaces/include/npu_csr.h',
                'asic/common.py', 'asic/physical.py', 'asic/synthesize.py',
                'asic/verify_rtl.py', 'asic/verify_gate.py', 'asic/other.py',
                'asic/constraints/core.sdc', 'asic/platform/lib.lib',
                'asic/platform/cells.lef', 'asic/platform/wires.tcl',
                'asic/platform/provenance.json', 'asic/rtl/top.sv', 'asic/README.md',
                'asic/toolchain/ignored.json', 'asic/build/ignored.sv',
                'asic/reports/run.json', 'asic/__pycache__/ignored.py',
            ]
            for name in files:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(name)
            with patch.object(common, 'ROOT', root), patch.object(common, 'HERE', root / 'asic'):
                for stage in ('rtl', 'synthesis', 'gate', 'physical'):
                    with self.subTest(stage=stage):
                        self.assertEqual(fast_source_inputs(stage), common.inputs(stage))


if __name__ == '__main__':
    unittest.main()
