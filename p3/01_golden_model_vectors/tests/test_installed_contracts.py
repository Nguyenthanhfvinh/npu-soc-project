from dataclasses import asdict
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import golden_reference as g
from fixtures import BASES, exact_regions, matrices
from vector_package import HERE, action_import, job_import, read_case, strict_json, regions_import
from installed_bindings import reference, p102, describe, abi, TileWave, source_paths
from crosscheck_vectors import check_live_case, check_request_case


class InstalledContractTests(unittest.TestCase):
    def test_actual_sources_are_installed_project_modules(self):
        self.assertEqual(len(source_paths()), 10)

    def test_all_exported_vectors_against_p102_p103(self):
        root = HERE / 'vectors'
        index = strict_json((root / 'index.json').read_bytes())
        for name in index['cases']:
            with self.subTest(vector=name):
                case, files = read_case(root, name)
                job = job_import(case['job'])
                self.assertEqual(p102.matmul_ref(case['a'], case['b']), case['expected_c'])
                self.assertEqual(reference.matmul_golden(case['a'], case['b']), case['expected_c'])
                self.assertEqual(reference.pack_operands(case['a'], case['b']), g.pack_operands(case['a'], case['b']))
                self.assertEqual(reference.compute_packed_gemm(files['a_packed.bin'], files['b_packed.bin'],
                                  job.m, job.n, job.k), files['c_packed.bin'])

    def test_all_exported_actions_and_wire_payloads_against_installed_contracts(self):
        root = HERE / 'vectors'
        for name in strict_json((root / 'index.json').read_bytes())['cases']:
            case, files = read_case(root, name)
            job = job_import(case['job'])
            cfg = abi.JobConfig(**asdict(job))
            actions = [action_import(a) for a in strict_json(files['actions.json'])]
            actual = reference.dma_plan(job.m, job.n, job.k, job.a_base, job.b_base, job.c_base)
            self.assertEqual([(a.kind, a.tile, a.chunk, a.addr, a.size) for a in actual],
                [(a['kind'], a['tile'], -1 if a['chunk'] is None else a['chunk'],
                  -1 if a['addr'] is None else a['addr'], a['size']) for a in actions])
            self.assertEqual([asdict(describe(abi.Action(a.kind, a.tile, a.chunk, a.addr, a.size), cfg, 1))
                              for a in actual], [a['wire'] for a in actions])

    def test_deterministic_small_matrix_crosschecks(self):
        # Separate seeded cases beyond the exported set; seed list is fixed.
        for seed in range(32):
            m, n, k = 1 + seed % 9, 1 + (seed * 3) % 10, (1, 9, 63, 64, 65)[seed % 5]
            a, b = matrices(m, n, k, seed + 301)
            with self.subTest(seed=seed, shape=(m, n, k)):
                self.assertEqual(g.gemm(a, b), p102.matmul_ref(a, b))
                self.assertEqual(g.gemm(a, b), reference.matmul_golden(a, b))
                self.assertEqual(g.pack_operands(a, b), reference.pack_operands(a, b))

    def test_dirty_vector_against_actual_tile_wave(self):
        case, files = read_case(HERE / 'vectors', 'dirty_1x10x65')
        output = bytearray()
        for tile in range(2):
            wave = TileWave(1, 8 if tile == 0 else 2)
            for chunk, valid_k in enumerate((64, 1)):
                start = (tile * 2 + chunk) * 512
                wave.run_chunk(files['a_packed.bin'][start:start + 512], files['b_packed.bin'][start:start + 512], valid_k)
            output.extend(wave.collect_packed())
        self.assertEqual(bytes(output), files['c_packed.bin'])

    def test_all_exported_request_checkpoints_against_actual_csr(self):
        for row in strict_json((HERE / 'vectors/request_cases.json').read_bytes())['cases']:
            with self.subTest(request=row['id']):
                job = job_import(row['job'])
                self.assertEqual(int(g.validate_job(job, regions_import(row['regions']), row['address_bits'])), row['expected_error'])
                self.assertEqual(check_request_case(row)['status'], 'PASS')

    def test_independent_artifact_drives_real_live_engines(self):
        self.assertEqual(check_live_case(HERE / 'vectors', 'mixed_signed')['status'], 'PASS')

    def test_exact_action_cap_oracle_agrees_with_installed_generator(self):
        job = g.Job(128, 256, 2688, 0x100000, 0x2000000, 0x4000000)
        expected = g.expected_actions(job, exact_regions(job))
        cfg = abi.JobConfig(**asdict(job))
        actual = abi.job_actions(cfg)
        self.assertEqual(len(expected), 65536)
        self.assertEqual(len(actual), 65536)
        self.assertEqual((expected[-1]['kind'], expected[-1]['tile'], expected[-1]['addr'], expected[-1]['size']),
                         (actual[-1].kind, actual[-1].tile, actual[-1].addr, actual[-1].size))
