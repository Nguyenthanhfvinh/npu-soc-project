"""Bind C3 evidence to a clean revision, its exact inputs, and complete logs."""
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re
import subprocess

PINNED_RTL = "4da1d20"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


@dataclass(frozen=True)
class Revision:
    head: str
    dirty: bool
    source_sha256: str

    @classmethod
    def capture(cls, root):
        head = git(root, "rev-parse", "HEAD").decode("ascii").strip()
        dirty = bool(git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"))
        if dirty or git(root, "diff", "--name-only", PINNED_RTL, "--", "fpga/zedboard/rtl",
                        "p4/assertions/npu_assertions.sv"):
            raise ValueError("qualification requires a clean revision with production RTL pinned")
        dv = root / "p3/09_pool_pack/dv"
        inputs = {root / name for name in
                  (dv / "adapter/production.f").read_text(encoding="utf-8").splitlines()}
        inputs.update(p for p in dv.rglob("*") if p.is_file() and
                      p.suffix in {".py", ".f", ".sv", ".md"})
        sources = {p.relative_to(root).as_posix(): sha256(p) for p in sorted(inputs)}
        source_sha = hashlib.sha256(json.dumps(sources, sort_keys=True).encode("utf-8")).hexdigest()
        return cls(head, dirty, source_sha)

    def match_current(self, root):
        if self != self.capture(root):
            raise ValueError("revision, source, or worktree changed during qualification")


def historical_revision(root, ref, windows_dv_checkout=False):
    """Reconstruct the exact committed source-set hash for archived evidence."""
    head = git(root, "rev-parse", ref + "^{commit}").decode("ascii").strip()
    dv = "p3/09_pool_pack/dv"
    filelist = git(root, "show", f"{head}:{dv}/adapter/production.f").decode("utf-8")
    entries = set(filelist.splitlines())
    entries.update(p for p in git(root, "ls-tree", "-r", "--name-only", head, dv)
                   .decode("utf-8").splitlines() if Path(p).suffix in {".py", ".f", ".sv", ".md"})
    if git(root, "diff", "--name-only", PINNED_RTL, head, "--",
           "fpga/zedboard/rtl", "p4/assertions/npu_assertions.sv"):
        raise ValueError("archived revision differs from the production pin")
    def checkout_blob(path):
        data = git(root, "show", f"{head}:{path}")
        # The archived R4 worktree predated the current checkout EOL policy.
        if (windows_dv_checkout and path.startswith(dv + "/")
                and Path(path).name not in {"production.f", "qualify.py"}):
            data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        return data

    blobs = {p: hashlib.sha256(checkout_blob(p)).hexdigest() for p in entries}
    fingerprint = hashlib.sha256(json.dumps(blobs, sort_keys=True).encode("utf-8")).hexdigest()
    return Revision(head, False, fingerprint)


RESULT = re.compile(r"(?:#\s*)?(C3_RESULT (?:PASS|FAIL)\b.*)")


def verify_transcript(log, row, expected_path=None):
    if expected_path is not None and row["log"] != expected_path:
        raise ValueError(f"log path does not match ticket: {row['log']}")
    markers = [m[1] for line in log.splitlines() if (m := RESULT.fullmatch(line.strip()))]
    if markers != row["markers"]:
        raise ValueError(f"result markers disagree with transcript: {row['log']}")
    questa = bool(re.search(r"(?m)^#\s*(?:vsim\b|//\s*Questa|Reading pref\.tcl)", log))
    verilator = bool(re.search(r"(?m)^-\s+V e r i l a t i o n|^-\s+.*Verilog \$finish", log))
    marker_prefixes = {line.lstrip().startswith("#") for line in log.splitlines()
                       if RESULT.fullmatch(line.strip())}
    if ((questa or True in marker_prefixes) and row["sim"] != "questa" or
            (verilator or False in marker_prefixes) and row["sim"] != "verilator"):
        raise ValueError(f"simulator disagrees with transcript: {row['log']}")


def clear_ledger(path):
    path.unlink(missing_ok=True)
    path.with_suffix(".partial").unlink(missing_ok=True)


def save_ledger(path, rows):
    # A consumer opens only the final path. An interruption leaves it absent.
    partial = path.with_suffix(".partial")
    with partial.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True) + "\n")
    partial.replace(path)


def row_inputs(revision, base, manifest, log):
    return dict(**asdict(revision),
                fixture_sha256=manifest["aggregate_sha256"],
                order_sha256=manifest["campaign_sha256"],
                bins_sha256=manifest["required_bins_sha256"],
                log=log.relative_to(base).as_posix(),
                log_sha256=sha256(log))


def verified_ledger(path, revision, expected_keys, key, manifests):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    keys = [key(row) for row in rows]
    if len(keys) != len(set(keys)) or set(keys) != expected_keys:
        raise ValueError("ledger is partial or has unexpected or duplicate tickets")
    base = path.parent.resolve()
    for row in rows:
        log = (base / row["log"]).resolve()
        if not log.is_relative_to(base):
            raise ValueError("ledger log is outside the evidence directory")
        current = row_inputs(revision, base, manifests[row["campaign"]], log)
        if any(row.get(name) != value for name, value in current.items()):
            raise ValueError(f"stale or inconsistent evidence for {key(row)}")
    return rows
