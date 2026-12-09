"""Dry-run tests of run_b3.py in a sparse local clone. No simulator is started.

python -B p3/10_integration/test_run_b3.py -v
"""
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import run_b3

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WRAPPER = "p3/10_integration/run_b3.py"
RTL = "fpga/zedboard/rtl"
INTEGRATED_TAG = "evidence/integrated-rtl-pin"


def git(cwd, *args):
    return subprocess.check_output(["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", *args],
                                   cwd=cwd, encoding="utf-8", stderr=subprocess.PIPE).strip()


def force(func, path, _):
    os.chmod(path, stat.S_IWRITE)
    func(path)


class WrapperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.repo = cls.tmp/"repo"
        git(ROOT, "clone", "-q", "-s", "-n", "--no-tags", str(ROOT), str(cls.repo))
        git(cls.repo, "sparse-checkout", "set", "fpga/zedboard", "p3/08_window_gen", "p3/05_cifar10_vgu",
            "p3/10_integration", "p4/assertions")
        git(cls.repo, "checkout", "-q", "--detach", "HEAD")
        cls.head = git(cls.repo, "rev-parse", "HEAD")
        for tag, pin in run_b3.EVIDENCE_TAGS.items():
            git(cls.repo, "tag", "-a", tag, pin, "-m", "Test evidence pin")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, onerror=force)

    def setUp(self):
        git(self.repo, "reset", "-q", "--hard", self.head)
        git(self.repo, "update-index", "--no-assume-unchanged", f"{RTL}/npu_top.sv")
        git(self.repo, "clean", "-qfdx")
        self.wrapper = self.repo/WRAPPER
        self.wrapper.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE/"run_b3.py", self.wrapper)   # the version under test, also before commit

    def run_wrapper(self, *args):
        # An empty PATH apart from git: a simulator could not start even by mistake.
        env = dict(os.environ, PATH=str(Path(shutil.which("git")).parent))
        return subprocess.run([sys.executable, "-B", str(self.wrapper), *args], cwd=self.repo, env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=120)

    def fails(self, text, *args):
        r = self.run_wrapper(*args)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(text, r.stderr)
        self.assertNotIn("DRY RUN PASS", r.stdout)

    def edit(self, path, old, new, count=None):
        path = self.repo/path
        text = path.read_text(encoding="utf-8")
        if count is not None:
            self.assertEqual(text.count(old), count)
        self.assertIn(old, text)
        path.write_text(text.replace(old, new), encoding="utf-8")

    def commit(self):
        git(self.repo, "commit", "-qam", "change")

    def replace_tag(self, tag, commit):
        git(self.repo, "tag", "-d", tag)
        git(self.repo, "tag", "-a", tag, commit, "-m", "Test evidence pin")

    def test_missing_tag(self):
        git(self.repo, "tag", "-d", INTEGRATED_TAG)
        self.addCleanup(git, self.repo, "tag", "-a", INTEGRATED_TAG, run_b3.PIN, "-m", "Test evidence pin")
        self.fails(f"refs/tags/{INTEGRATED_TAG} is missing or cannot resolve to a commit")

    def test_tag_points_at_wrong_commit(self):
        self.replace_tag(INTEGRATED_TAG, run_b3.B3_PIN)
        self.addCleanup(self.replace_tag, INTEGRATED_TAG, run_b3.PIN)
        self.fails(f"refs/tags/{INTEGRATED_TAG} resolves to {run_b3.B3_PIN}, expected {run_b3.PIN}")

    def test_tag_object_sha_is_not_a_commit_pin(self):
        tag_object = git(self.repo, "rev-parse", "--verify", f"refs/tags/{INTEGRATED_TAG}")
        self.assertEqual(git(self.repo, "cat-file", "-t", tag_object), "tag")
        self.edit(WRAPPER, run_b3.PIN, tag_object, 1)
        self.fails(f"refs/tags/{INTEGRATED_TAG} resolves to {run_b3.PIN}, expected {tag_object}")

    def test_dry_run_passes_and_lists_every_difference(self):
        r = self.run_wrapper()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("DRY RUN PASS", r.stdout)
        for name in ("m_zed_ctrl_csr", "npu_csr", "npu_platform_wrapper", "npu_pool_pack", "npu_top",
                     "zedboard_npu_subsys"):
            self.assertRegex(r.stdout, rf"(?m)^  [AM] {RTL}/{name}\.sv \w{{12}} -> \w{{12}} \+\d+ -\d+$")
        self.assertIn("8/9 digests match", r.stdout)
        status = subprocess.check_output(["git", "status", "--porcelain"], cwd=self.repo, text=True).splitlines()
        self.assertTrue(all("p3/10_integration/" in line for line in status), status)

    def test_edited_rtl(self):
        self.edit(f"{RTL}/npu_pool_pack.sv", "endmodule", "// x\nendmodule")
        self.fails("differs from 4da1d20")

    def test_committed_rtl_change(self):
        self.edit(f"{RTL}/npu_window_gen.sv", "endmodule", "// x\nendmodule")
        self.commit()
        self.fails("differs from 4da1d20")

    def test_staged_then_reverted_rtl_change(self):
        path = self.repo/RTL/"npu_csr.sv"
        original = path.read_bytes()
        path.write_bytes(original + b"// x\n")
        git(self.repo, "add", f"{RTL}/npu_csr.sv")
        path.write_bytes(original)
        self.fails("differs from 4da1d20")

    def test_deleted_rtl(self):
        (self.repo/RTL/"npu_pool_pack.sv").unlink()
        self.fails("differs from 4da1d20")

    def test_untracked_rtl(self):
        (self.repo/RTL/"extra.sv").write_text("module extra; endmodule\n", encoding="utf-8")
        self.fails("untracked files")

    def test_changed_filelist(self):
        pinned_files = [f"{RTL}/npu_pool_pack.sv", f"{RTL}/npu_top.sv"]
        subsystem = SimpleNamespace(
            PIN=run_b3.B3_PIN,
            pinned_sources=lambda: [run_b3.ROOT/pinned_files[0]],
        )
        with (patch.dict(sys.modules, {"run_subsystem": subsystem}),
              patch.object(sys, "path", sys.path.copy()),
              patch.object(run_b3, "git", return_value="\n".join(pinned_files))):
            with self.assertRaisesRegex(run_b3.CheckError, "pinned file list is not that of 4da1d20"):
                run_b3.load_b3()

    def test_hidden_edit(self):
        git(self.repo, "update-index", "--assume-unchanged", f"{RTL}/npu_top.sv")
        self.edit(f"{RTL}/npu_top.sv", "endmodule", "// x\nendmodule")
        self.fails("files hidden from git status")

    def test_edited_assertions(self):
        self.edit("p4/assertions/npu_assertions.sv", "endmodule", "// x\nendmodule")
        self.fails("differs from 4da1d20")

    def test_edited_b3_files(self):
        for path in ("tb/wg_tb_top.sv", "adapter/wg_dut_adapter.sv", "formal/hp0_ready_formal.sv"):
            self.edit(f"p3/08_window_gen/dv/{path}", "endmodule", "// x\nendmodule")
            self.fails("differs from 53e91de")
            git(self.repo, "checkout", "-q", "--", f"p3/08_window_gen/dv/{path}")

    def test_committed_b3_change(self):
        self.edit("p3/08_window_gen/dv/run_subsystem.py", "94e31ee88eba671ce90f81879515f04d375ecdb0",
                  "4da1d20c12e3284a5757608cc72ddfe12b1c003c", 1)
        self.commit()
        self.fails("differs from 53e91de")

    def test_changed_oracle_source(self):
        for path in ("p3/08_window_gen/golden.py", "p3/08_window_gen/SPEC.md"):
            with (self.repo/path).open("a", encoding="utf-8") as f:
                f.write("\n")
            self.fails("oracle sources that differ from the freeze")
            git(self.repo, "checkout", "-q", "--", path)

    def test_old_workbook(self):
        git(self.repo, "checkout", "-q", "94e31ee", "--", "fpga/zedboard/spec/zedboard_postproc_csr.xlsx")
        self.fails("differs from 4da1d20")

    def test_wrong_expected_blob_or_set(self):
        self.edit(WRAPPER, "122d8628258d151072ac52fad442726b214fda6b", "0"*39+"1", 1)
        self.fails("unexpected difference set: blob mismatch")
        shutil.copyfile(HERE/"run_b3.py", self.wrapper)
        text = self.wrapper.read_text(encoding="utf-8")
        line = next(l for l in text.splitlines() if l.strip().startswith('RTL+"/npu_top.sv"'))
        self.edit(WRAPPER, line+"\n", "", 1)
        self.fails("unexpected difference set")

    def test_wrong_pin(self):
        for wrong_pin in (run_b3.B3_PIN, "1"*40):
            with self.subTest(wrong_pin=wrong_pin):
                shutil.copyfile(HERE/"run_b3.py", self.wrapper)
                self.edit(WRAPPER, run_b3.PIN, wrong_pin, 1)
                self.fails(f"refs/tags/{INTEGRATED_TAG} resolves to {run_b3.PIN}, expected {wrong_pin}")

    def test_stage_needs_out_and_ignored_directory(self):
        for args in (("--stage", "matrix"), ("--out", "obj/x"), ("--sim", "questa")):
            self.assertEqual(self.run_wrapper(*args).returncode, 2)
        self.fails("git-ignored", "--stage", "matrix", "--out", str(self.repo/"p3/plain"))
        self.assertFalse((self.repo/"p3/plain").exists())

    def test_stage_order(self):
        out = str(self.repo/"obj/b3")
        self.fails("directed needs the finished matrix", "--stage", "directed", "--out", out)
        self.fails("burst needs the finished matrix", "--stage", "burst", "--out", out)


if __name__ == "__main__":
    unittest.main()
