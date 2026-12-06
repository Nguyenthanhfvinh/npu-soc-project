"""Host tests for pk_pair.py and the request/readback decode of diagnostic.tcl. No board access.

python -B p3/06_upgrade_profile/test_pk_cells.py -v
The XSDB commands are Tcl stubs and the runs are synthetic records built from the frozen manifest.
Set PK_PAIR_RUNS to a directory of host run.py outputs to check real pairs as well.
"""
import copy
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import pk_pair  # noqa: E402
from build import APPS, FIRMWARE_SOURCES, HERE as FW, MODEL, digest, source_digest  # noqa: E402

GOLD = pk_pair.read(pk_pair.WORKLOAD/"reports/goldens.json")
CONTRACT = pk_pair.read(pk_pair.WORKLOAD/"reports/derived.json")
ALLOC = [dict(layer=j["layer"], post=j["post"], vgu_mode_bits="0x60" if j["post"] == "vgu_relu" else "0x0")
         for j in CONTRACT["gemm"]]
EXT = {("off", "off", 0): [0x60]*4+[0], ("off", "on", 0): [0xe0]*4+[0],
       ("on", "off", 0): [0x6c]*4+[0x0c], ("on", "on", 0): [0xec]*4+[0x0c],
       ("off", "off", 1): [0x60, 0x160, 0x60, 0x160, 0], ("off", "on", 1): [0xe0, 0x1e0, 0xe0, 0x1e0, 0],
       ("on", "off", 1): [0x6c, 0x16c, 0x6c, 0x16c, 0x0c], ("on", "on", 1): [0xec, 0x1ec, 0xec, 0x1ec, 0x0c]}


def record(policy, wg, pk, backend="board"):
    parity = {f"diagnostic.{t['boundary']}.bin": dict(bytes=t["bytes"]*100, sha256="1"*64)
              for t in CONTRACT["tensors"] if not re.fullmatch(r"conv\d\.acc", t["boundary"])}
    parity.update({f"diagnostic.conv{i}.packed_c8": dict(bytes=1, sha256=str(i)*64) for i in (1, 2, 3, 4)})
    if pk:
        for i in (2, 4):
            del parity[f"diagnostic.conv{i}.packed_c8"], parity[f"diagnostic.conv{i}.out.bin"]
    ext = [hex(v) for v in EXT[policy, wg, pk]]
    board = {f"board.{k}.bin": dict(bytes=1, sha256=GOLD["files"][f"board.{k}.bin"]["sha256"])
             for k in ("logits", "argmax")}
    hw = "b"*64 if backend == "board" else None
    return dict(backend=backend, mode="vgu", executable_sha256="e"*64, firmware_sha256=pk_pair.FIRMWARE_SHA256,
                model_sha256=pk_pair.MODEL_SHA256, inputs={"board.input.bin": "1"},
                gemm_options=dict(pk_pair.D2[policy]), dma_policy=policy, warmup_images=0,
                timer_hz=pk_pair.TIMER_HZ, completion="poll", bitstream_sha256=hw, xsa_sha256=hw, result="PASS",
                passes=dict(diagnostic=dict(job_ext_ctrl=list(ext), samples=100, parity=parity),
                            board=dict(job_ext_ctrl=list(ext), samples=1000, correct=771, parity=board)))


def rows(pk):
    stages = {f"{a['layer']}.{s}": 1000 for a in ALLOC for s in ("cfg", "prep", "gemm", "post", "pool")}
    if pk:
        stages.update({"conv2.post": 0, "conv2.pool": 0, "conv4.post": 0, "conv4.pool": 100, "conv3.prep": 1200})
    return [dict(test_index=i, label=0, prediction=0 if n < 771 else 1, **stages, cpu=10000,
                 e2e=(90000 if pk else 100000)+n) for n, i in enumerate(GOLD["test_indices"]["board"])]


class PairTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.policy, self.wg = "on", "on"
        self.reset()

    def reset(self, backend="board"):
        self.c, self.p = (record(self.policy, self.wg, k, backend) for k in (0, 1))
        self.rc, self.rp = rows(0), rows(1)

    def pair(self, policy=None, wg=None):
        for name, run, table in (("c", self.c, self.rc), ("p", self.p, self.rp)):
            d = self.tmp/name
            d.mkdir(exist_ok=True)
            (d/"summary.json").write_text(json.dumps(run), encoding="utf-8")
            (d/"build.json").write_text(json.dumps(dict(allocation=ALLOC)), encoding="utf-8")
            with (d/"samples.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, table[0])
                w.writeheader()
                w.writerows(table)
        return pk_pair.pair(self.tmp/"c", self.tmp/"p", self.tmp/"o.json", policy or self.policy, wg or self.wg)

    def rejects(self, check, **kw):
        (self.tmp/"o.json").unlink(missing_ok=True)
        with self.assertRaises(ValueError) as e:
            self.pair(**kw)
        self.assertIn(check, str(e.exception).removeprefix("PK pairing failed: ").split(", "))
        self.assertFalse((self.tmp/"o.json").exists())

    def test_pinned_digests_match_repository(self):
        self.assertEqual(source_digest([FW/APPS["bench"][0], *FIRMWARE_SOURCES]), pk_pair.FIRMWARE_SHA256)
        self.assertEqual(digest(MODEL), pk_pair.MODEL_SHA256)
        recorded = (ROOT/"p3/09_pool_pack/reports/C_SYSQUAL.md").read_text(encoding="utf-8")
        self.assertIn(pk_pair.FIRMWARE_SHA256, recorded)
        self.assertIn(source_digest([FW/APPS["vgutest"][0], *FIRMWARE_SOURCES]), recorded)

    def test_ext_words(self):
        pooled = pk_pair.pk_layers(CONTRACT, "on")
        self.assertEqual(sorted(pooled), ["conv2", "conv4"])
        for (policy, wg, pk), want in EXT.items():
            self.assertEqual(pk_pair.expected_ext(ALLOC, pooled, policy, wg, bool(pk)), want)

    def test_shipping_pair_passes_decided_gates(self):
        r = self.pair()
        self.assertEqual((r["gated"], r["verdict"]), (True, "PASS"))
        self.assertEqual(r["hp0_write_saving"]["expected_bytes_per_image"], 18432)
        self.assertEqual(r["hp0_write_saving"]["status"], "RTL_TRACE_ACCEPTED")
        t = r["targets"]
        self.assertEqual({k: v["gate"] for k, v in t.items()}, {
            "mean_e2e_reduction_ge_2pct": "DECIDED", "p95_candidate_le_control": "DECIDED",
            "pooled_arm_reduction_ge_75pct_as_charged": "INFORMATION",
            "pooled_arm_reduction_ge_75pct_with_consumer_prep": "DECIDED"})
        self.assertAlmostEqual(t["pooled_arm_reduction_ge_75pct_as_charged"]["reduction"], 1-100/4000)
        self.assertAlmostEqual(t["pooled_arm_reduction_ge_75pct_with_consumer_prep"]["reduction"], 1-300/4000)

    def test_o5_gates_on_consumer_prep(self):
        for row in self.rp:                       # as_charged still 97.5% lower, prep moves 1,000 ticks
            row["conv3.prep"] = 2000
        r = self.pair()
        t = r["targets"]
        self.assertTrue(t["pooled_arm_reduction_ge_75pct_as_charged"]["met"])
        self.assertFalse(t["pooled_arm_reduction_ge_75pct_with_consumer_prep"]["met"])
        self.assertEqual(r["verdict"], "FAIL")

    def test_informational_pairs_are_not_gated(self):
        for policy, wg in (("off", "on"), ("on", "off"), ("off", "off")):
            self.policy, self.wg = policy, wg
            self.reset()
            self.assertEqual(self.pair()["verdict"], "NOT_GATED")

    def test_host_pair_is_not_gated(self):
        self.reset("host")
        self.assertEqual(self.pair()["verdict"], "NOT_GATED")

    def test_missed_timing_gates_fail(self):
        for e2e in (99000, 100001):
            for n, row in enumerate(self.rp):
                row["e2e"] = e2e+n
            self.assertEqual(self.pair()["verdict"], "FAIL")
        self.reset()
        for row in self.rp[:100]:                 # mean still 2% lower, tail worse
            row["e2e"] = 120000
        r = self.pair()
        self.assertTrue(r["targets"]["mean_e2e_reduction_ge_2pct"]["met"])
        self.assertFalse(r["targets"]["p95_candidate_le_control"]["met"])
        self.assertEqual(r["verdict"], "FAIL")

    def test_wrong_pk_bits(self):
        for pas in pk_pair.PASSES:
            for job in range(5):
                for run, check in (("p", "candidate_pk_on"), ("c", "control_pk_off")):
                    self.reset()
                    ext = getattr(self, run)["passes"][pas]["job_ext_ctrl"]
                    ext[job] = hex(int(ext[job], 16) ^ 0x100)
                    self.rejects(check)

    def test_extra_changed_bit(self):
        for bit in (0, 1, 2, 3, 4, 5, 6, 7, 9, 31):
            for job in range(5):
                self.reset()
                ext = self.p["passes"]["board"]["job_ext_ctrl"]
                ext[job] = hex(int(ext[job], 16) ^ (1 << bit))
                self.rejects("ext_except_pk")
        self.reset()
        for run in (self.c, self.p):              # same extra bit in both runs is still wrong
            ext = run["passes"]["board"]["job_ext_ctrl"]
            ext[1] = hex(int(ext[1], 16) | 0x10)
        self.rejects("control_pk_off")

    def test_missing_job_readback(self):
        for run in (self.c, self.p):
            run["passes"]["diagnostic"]["job_ext_ctrl"].pop()
        self.rejects("candidate_pk_on")

    def test_wrong_image_count(self):
        self.rp.pop()
        self.rejects("image_count")
        self.reset()
        self.rc.pop()
        self.rp.pop()
        self.rejects("image_count")
        for pas, n in (("board", 999), ("diagnostic", 99)):
            self.reset()
            self.p["passes"][pas]["samples"] = n
            self.rejects(f"{pas}_samples")

    def test_wrong_image_order(self):
        for t in (self.rc, self.rp):
            t[0]["test_index"], t[1]["test_index"] = t[1]["test_index"], t[0]["test_index"]
        self.rejects("frozen_image_order")

    def test_mismatched_logits(self):
        for key in ("logits", "argmax"):
            self.reset()
            self.p["passes"]["board"]["parity"][f"board.{key}.bin"]["sha256"] = "0"*64
            self.rejects(f"{key}_identical")
            self.c["passes"]["board"]["parity"][f"board.{key}.bin"]["sha256"] = "0"*64
            self.rejects(f"{key}_frozen")
            self.reset()
            for run in (self.c, self.p):
                del run["passes"]["board"]["parity"][f"board.{key}.bin"]
            self.rejects(f"{key}_identical")

    def test_wrong_digest(self):
        for key in ("executable_sha256", "firmware_sha256", "model_sha256", "bitstream_sha256", "xsa_sha256"):
            self.reset()
            self.p[key] = "0"*64
            self.rejects(key)
            self.reset()
            self.c[key] = self.p[key] = None
            self.rejects(key)
        for key, check in (("firmware_sha256", "pinned_firmware"), ("model_sha256", "pinned_model")):
            self.reset()
            self.c[key] = self.p[key] = "0"*64
            self.rejects(check)

    def test_diagnostic_parity(self):
        self.p["passes"]["diagnostic"]["parity"]["diagnostic.pool1.out.bin"]["sha256"] = "0"*64
        self.rejects("diagnostic_tensors")
        self.reset()
        del self.p["passes"]["diagnostic"]["parity"]["diagnostic.pool2.out.bin"]
        self.rejects("candidate_diagnostic_set")
        self.reset()                              # an unpooled tensor must not appear with PK on
        self.p["passes"]["diagnostic"]["parity"]["diagnostic.conv2.out.bin"] = copy.deepcopy(
            self.c["passes"]["diagnostic"]["parity"]["diagnostic.conv2.out.bin"])
        self.rejects("candidate_diagnostic_set")

    def test_accuracy_and_predictions(self):
        self.rp[0]["prediction"] = 5
        self.rejects("prediction")
        self.rc[0]["prediction"] = 5
        self.rejects("correct_771")
        self.reset()
        self.p["passes"]["board"]["correct"] = 770
        self.rejects("correct_771")

    def test_swapped_and_mixed_pairs(self):
        self.c, self.p = self.p, self.c
        self.rejects("control_pk_off")
        self.reset()
        self.rejects("dma_policy_fixed", policy="off")
        self.reset()
        self.rejects("control_pk_off", wg="off")
        self.reset()
        self.p = record("off", "on", 1)
        self.rejects("dma_policy")
        self.reset()
        self.p["result"] = "FAILED"
        self.rejects("both_pass")
        self.reset()
        for run in (self.c, self.p):
            run["backend"] = "other"
        self.rejects("known_backend")

    @unittest.skipUnless(os.environ.get("PK_PAIR_RUNS"), "PK_PAIR_RUNS not set")
    def test_real_host_pairs(self):
        base = Path(os.environ["PK_PAIR_RUNS"])
        for policy in ("off", "on"):
            for wg in ("off", "on"):
                off, on = (base/f"run_vgu_d2{policy}_wg{wg}_pk{pk}" for pk in ("off", "on"))
                r = pk_pair.pair(off, on, self.tmp/"o.json", policy, wg)
                self.assertEqual((r["verdict"], len(r["omitted_diagnostics"])), ("NOT_GATED", 4))
                for bad in ((on, off), (off, off), (on, on)):
                    with self.assertRaises(ValueError):
                        pk_pair.pair(*bad, self.tmp/"o.json", policy, wg)


STUB = r'''
rename after {}
proc after args {}
proc log s {puts "CALL $s"}
proc targets args {}
proc connect {} {log connect}
proc disconnect {} {}
proc rst args {log rst}
proc fpga args {log fpga}
proc dow args {log dow}
proc mwr args {}
proc con {} {incr ::job}
proc stop {} {}
proc state {} {return Stopped}
proc bpadd args {return 1}
proc bpremove args {}
proc ps7_init {} {}
proc ps7_post_config {} {}
proc rrd args {
    if {[lindex $args end] eq "pc"} {return "pc: 00001000"}
    return "r0: 00000000"
}
set job -1
array set fixed {0xf8000170 0x00100a00 0x43c02604 1 0x43c02608 0 0x43c02704 0x00208001 0x43c02708 0
    0x43c02008 1 0x43c0200c 2 0x43c02010 3 0x43c02014 4 0x43c02018 5}
set series(0x43c00038) {1024 1024 256 256 1}
set series(0x43c0003c) {16 16 32 32 10}
set series(0x43c00040) {27 144 144 288 2048}
set series(0x43c02600) {0x01032020 0x01102020 0x01101010 0x01201010 0}
set series(0x43c02700) {0 0x2020 0x2020 0x1010 0x1010}
proc mrd args {
    set addr [lindex $args end]
    if {[info exists ::series($addr)]} {return [lindex $::series($addr) $::job]}
    return $::fixed($addr)
}
'''


@unittest.skipUnless(shutil.which("tclsh"), "tclsh not found")
class DiagnosticTests(unittest.TestCase):
    def source(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp/"init.tcl").write_text("", encoding="utf-8")
            script = tmp/"t.tcl"
            script.write_text(STUB + body.replace("@INIT@", (tmp/"init.tcl").as_posix()) +
                              f"\nsource {{{(HERE/'diagnostic.tcl').as_posix()}}}\n", encoding="utf-8")
            return subprocess.run([shutil.which("tclsh"), str(script)], capture_output=True, text=True, timeout=60)

    def counters(self, request, words, extra=""):
        return self.source(f"set series(0x43c02000) {{{' '.join(map(str, words))}}}\n{extra}\n"
                           f"set argv [list counters bit {{@INIT@}} elf input {request} 0x1000]")

    def cells(self):
        for (policy, wg, pk), words in EXT.items():
            yield 1 | (4 if policy == "on" else 2) | (8 if wg == "on" else 0) | 16*pk, words, pk

    def test_every_vgu_cell(self):
        for request, words, pk in self.cells():
            r = self.counters(request, words)
            self.assertEqual(r.returncode, 0, r.stderr)
            got = re.findall(r"^(conv\d) PK_GEOM=(\w+) PK_CAP=0x00208001 PK_STS=0x00000000$", r.stdout, re.M)
            self.assertEqual(got, [("conv2", "0x00002020"), ("conv4", "0x00001010")] if pk else [])
            self.assertEqual(len(re.findall(r"^\w+ \d+ \d+ \d+ \w+ 1 2 3 4 5$", r.stdout, re.M)), 5)

    def test_raw_cells(self):
        for request in (2, 4, 10, 12):
            base = 12 if request & 4 else 0
            words = [base | (128 if request & 8 else 0)]*4 + [base]
            self.assertEqual(self.counters(request, words).returncode, 0)

    def test_refused_requests_never_touch_the_board(self):
        for request in (0, 1, 6, 7, 8, 9, 14, 15, 16, 17, 18, 20, 22, 23, 24, 25, 26, 28, 30, 31, 32, 61, "x"):
            r = self.counters(request, EXT["on", "on", 1])
            self.assertEqual(r.returncode, 1, request)
            self.assertNotIn("CALL", r.stdout)

    def test_no_arguments_never_touch_the_board(self):
        r = self.source("set argv {}")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("CALL", r.stdout)

    def test_wrong_ext_bits(self):
        for request, words, _ in self.cells():
            for job in range(5):
                for bit in (0x100, 0x10, 0x200):
                    bad = list(words)
                    bad[job] ^= bit
                    r = self.counters(request, bad)
                    self.assertEqual(r.returncode, 1)
                    self.assertIn("Unexpected job mode", r.stderr)

    def test_wrong_pk_registers(self):
        for extra in ("set series(0x43c02700) {0 0 0x2020 0x1010 0}",
                      "set series(0x43c02700) {0 0x2020 0 0x2020 0}",
                      "set series(0x43c02700) {0 0x12020 0 0x1010 0}",
                      "set fixed(0x43c02704) 0x00208002", "set fixed(0x43c02704) 0",
                      *(f"set fixed(0x43c02708) {i}" for i in range(1, 6))):
            for request in (19, 21, 27, 29):
                key = ("on" if request & 4 else "off", "on" if request & 8 else "off", 1)
                r = self.counters(request, EXT[key], extra)
                self.assertEqual(r.returncode, 1, extra)
                self.assertIn("PK readback", r.stderr)

    def test_selftest_gate(self):
        for checks, errors, want in ((78, 0, 0), (82, 0, 1), (77, 0, 1), (78, 1, 1)):
            r = self.source(f"set fixed(0x10fe0008) {checks}\nset fixed(0x10fe0010) {errors}\n"
                            "set fixed(0x10fe0014) 0\nset argv {selftest bit @INIT@ elf 0x1000 78}")
            self.assertEqual(r.returncode, want, r.stderr)


if __name__ == "__main__":
    unittest.main()
