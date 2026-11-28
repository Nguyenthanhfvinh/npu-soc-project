"""Export/read back GDS only after a source-bound detailed-route execution."""
import argparse
import json
import sys
from pathlib import Path
from common import HERE, ROOT, BUILD, REPORTS, artifact, check, command, environment, now, require, save, sha


def layout_environment():
    runtime = HERE / "toolchain/layout_native/root"
    env = environment()
    env["LD_LIBRARY_PATH"] = ":".join(map(str, [runtime / "usr/lib/klayout", runtime / "usr/lib/x86_64-linux-gnu",
                                             runtime / "usr/lib/x86_64-linux-gnu/pulseaudio", runtime / "lib/x86_64-linux-gnu"]))
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["QT_PLUGIN_PATH"] = str(runtime / "usr/lib/x86_64-linux-gnu/qt5/plugins")
    env.pop("PYTHONHOME", None)
    env["RUBYOPT"] = "--disable-gems --disable-did_you_mean"
    ruby_paths = [runtime / "usr/lib/ruby/vendor_ruby"]
    for folder in (runtime / "usr/lib/ruby", runtime / "usr/lib/x86_64-linux-gnu/ruby"):
        if folder.exists():
            ruby_paths.extend(p for p in folder.iterdir() if p.is_dir() and p.name[0].isdigit())
    env["RUBYLIB"] = ":".join(map(str, ruby_paths))
    return env


def main(check_only=False):
    record_path = REPORTS / "streamout.json"
    physical = check("physical")
    require("asic/build/routed.def" in physical["artifacts"], "No accepted detailed-route DEF")
    assets = HERE / "toolchain/layout_assets"
    source_paths = [Path(__file__), HERE / "layout_stream.py", HERE / "common.py", REPORTS / "physical.json",
                    BUILD / "routed.def", assets / "provenance.json",
                    assets / "platforms/nangate45/FreePDK45.lyt",
                    assets / "platforms/nangate45/gds/NangateOpenCellLibrary.gds",
                    HERE / "platform/nangate45/lef/NangateOpenCellLibrary.tech.lef",
                    HERE / "platform/nangate45/lef/NangateOpenCellLibrary.macro.mod.lef"]
    wheel_root = HERE / "toolchain/python_layout"
    source_paths.append(wheel_root / "provenance.json")
    source_paths.extend(p for p in sorted((wheel_root / "klayout").rglob("*"))
                        if p.is_file() and p.suffix in (".py", ".so"))
    fingerprints = {p.relative_to(ROOT).as_posix(): sha(p) for p in source_paths}
    if check_only:
        record = json.loads(record_path.read_text())
        require(record["status"] == "PASS" and record["inputs"] == fingerprints, "Stream evidence stale/non-PASS")
        for path, digest in record["artifacts"].items():
            require(sha(ROOT / path) == digest, "Stream artifact changed: " + path)
        for row in record["commands"]:
            require(row["returncode"] == 0 and sha(ROOT / row["log"]) == row["sha256"], "Stream command changed")
        print("GDS stream/readback integrity PASS; physical sign-off OPEN")
        return
    record = {"status": "RUNNING", "started_utc": now(), "inputs": fingerprints,
              "commands": [], "artifacts": {}, "physical_signoff": False}
    try:
        env = environment()
        env["PYTHONPATH"] = str(wheel_root)
        record["klayout_version"] = json.loads((wheel_root / "provenance.json").read_text())["version"]
        record["python_executable_sha256"] = sha(sys.executable)
        command(record, [sys.executable, "-B", HERE / "layout_stream.py"], "streamout", env=env, timeout=1800)
        record["metrics"] = json.loads((REPORTS / "stream_metrics.json").read_text())
        for path in [BUILD / "npu_asic_top.gds", REPORTS / "stream_metrics.json"]:
            artifact(record, path)
        require(fingerprints == {p.relative_to(ROOT).as_posix(): sha(p) for p in source_paths}, "Stream inputs changed")
        record["status"] = "PASS"
    except Exception as exc:
        record["status"] = "FAIL"
        record["error"] = str(exc)
        raise
    finally:
        record["finished_utc"] = now()
        save(record_path, record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    main(args.check)
