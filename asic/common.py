"""Source-bound execution records for the independent ASIC work area."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPORTS = HERE / "reports"
BUILD = HERE / "build"
LIB = HERE / "platform/nangate45/lib/NangateOpenCellLibrary_typical.lib"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


def inputs(stage):
    # Pin the actual transitive sources used by HAL/workloads and the ASIC flow.
    paths = set()
    for folder in [ROOT / "p4", ROOT / "p3", ROOT / "platform/cheshire_v0"]:
        for p in folder.rglob("*"):
            if p.is_file() and not any(x in p.relative_to(folder).parts for x in
                                      ("reports", "__pycache__", "archive")) and p.name != "SHA256SUMS.txt":
                paths.add(p)
    paths.add(ROOT / "p2/01_register_abi_interfaces/include/npu_csr.h")
    stage_scripts = {"synthesis": "synthesize.py", "rtl": "verify_rtl.py",
                     "physical": "physical.py", "gate": "verify_gate.py"}
    for p in HERE.rglob("*"):
        if p.is_file() and not any(x in p.relative_to(HERE).parts for x in
                                  ("reports", "build", "toolchain", "__pycache__")):
            if p.suffix == ".py" and p.name not in ("common.py", stage_scripts[stage]):
                continue
            if p.suffix in (".sdc", ".tcl", ".lef") and stage != "physical":
                continue
            if p.suffix == ".lib" and stage == "rtl":
                continue
            if p.suffix in (".py", ".sv", ".sdc", ".tcl", ".lib", ".lef", ".json"):
                paths.add(p)
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(paths)}


def command(record, args, name, *, env=None, timeout=1800):
    started = now()
    proc = subprocess.run([str(x) for x in args], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=timeout)
    log = REPORTS / (name + ".log")
    log.parent.mkdir(exist_ok=True)
    log.write_text(json.dumps(list(map(str, args))) + "\n" + proc.stdout + "\nSTDERR:\n" + proc.stderr)
    record["commands"].append({"argv": list(map(str, args)), "started_utc": started,
                               "finished_utc": now(), "returncode": proc.returncode,
                               "log": log.relative_to(ROOT).as_posix(), "sha256": sha(log)})
    require(proc.returncode == 0, name + " failed: " + (proc.stdout + proc.stderr)[-3000:])
    return proc.stdout


def execute(stage, function):
    REPORTS.mkdir(exist_ok=True)
    BUILD.mkdir(exist_ok=True)
    record = {"status": "RUNNING", "stage": stage, "started_utc": now(),
              "inputs": inputs(stage), "commands": [], "artifacts": {},
              "physical_signoff": False}
    try:
        function(record)
        require(record["inputs"] == inputs(stage), "Inputs changed during execution")
        record["status"] = "PASS"
    except Exception as exc:
        record["status"] = "FAIL"
        record["error"] = str(exc)
        raise
    finally:
        record["finished_utc"] = now()
        save(REPORTS / (stage + ".json"), record)


def artifact(record, path):
    path = Path(path)
    record["artifacts"][path.relative_to(ROOT).as_posix()] = sha(path)


def check(stage):
    record = json.loads((REPORTS / (stage + ".json")).read_text())
    require(record["status"] == "PASS", stage + " is not PASS")
    require(record["inputs"] == inputs(stage), stage + " source fingerprints are stale")
    for row in record["commands"]:
        require(row["returncode"] == 0 and sha(ROOT / row["log"]) == row["sha256"], "Command/log changed")
    for path, digest in record["artifacts"].items():
        require(sha(ROOT / path) == digest, "Artifact changed: " + path)
    print(stage + " source/artifact integrity PASS")
    return record


def environment():
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONOPTIMIZE", None)
    return env
