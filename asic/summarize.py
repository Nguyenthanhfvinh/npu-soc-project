"""Publish an honest ASIC milestone table from source-bound stage records."""
import argparse
from functools import lru_cache
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import common
from common import ROOT
from common import HERE, REPORTS, check, now, save, sha


def fast_source_inputs(stage):
    """The common.inputs inventory, pruning excluded trees before traversing.

    rglob followed by filtering needlessly walks the unpacked toolchains and
    archived GDS databases. File selection and hashes remain identical.
    """
    root, here = common.ROOT, common.HERE
    paths = set()

    def files(folder, excluded):
        for directory, names, filenames in os.walk(folder):
            names[:] = [name for name in names if name not in excluded]
            for name in filenames:
                path = Path(directory) / name
                if path.is_file():
                    yield path

    for folder in (root / 'p4', root / 'p3', root / 'platform/cheshire_v0'):
        paths.update(path for path in files(folder, {'reports', '__pycache__', 'archive'})
                     if path.name != 'SHA256SUMS.txt')
    paths.add(root / 'p2/01_register_abi_interfaces/include/npu_csr.h')
    drivers = dict(synthesis='synthesize.py', rtl='verify_rtl.py',
                   physical='physical.py', gate='verify_gate.py')
    for path in files(here, {'reports', 'build', 'toolchain', '__pycache__'}):
        if path.suffix == '.py' and path.name not in ('common.py', drivers[stage]):
            continue
        if path.suffix in ('.sdc', '.tcl', '.lef') and stage != 'physical':
            continue
        if path.suffix == '.lib' and stage == 'rtl':
            continue
        if path.suffix in ('.py', '.sv', '.sdc', '.tcl', '.lib', '.lef', '.json'):
            paths.add(path)
    return {path.relative_to(root).as_posix(): common.sha(path) for path in sorted(paths)}


def command_hash_cache(hash_file):
    """Reuse a digest only while the file's identity and metadata stay fixed.

    The cache belongs to one read-only collection, never to a saved PASS gate.
    In particular, nanosecond change time detects content edits even if the
    original modification timestamp is restored.
    """
    cache = {}

    def signature(stat):
        return (stat.st_dev, stat.st_ino, stat.st_size,
                stat.st_mtime_ns, stat.st_ctime_ns)

    def cached(path):
        path = Path(path).resolve()
        before = path.stat()
        key = (path, *signature(before))
        digest = cache.get(key)
        if digest is None:
            digest = hash_file(path)
        after = path.stat()
        if signature(before) != signature(after):
            raise ValueError('File changed during evidence hashing: ' + str(path))
        cache[key] = digest
        return digest

    return cached


def collect():
    rows = {}
    for name in ("rtl", "synthesis", "gate", "physical"):
        path = REPORTS / (name + ".json")
        if not path.exists():
            rows[name] = {"status": "NOT_RUN"}
            continue
        raw = json.loads(path.read_text())
        item = {"status": raw["status"], "record_sha256": sha(path),
                "started_utc": raw["started_utc"], "finished_utc": raw.get("finished_utc")}
        if raw["status"] == "PASS":
            try:
                check(name)
                if name in ("gate", "physical"):
                    if raw["synthesis_record_sha256"] != sha(REPORTS / "synthesis.json"):
                        raise ValueError("Upstream synthesis record changed")
                if "metrics" in raw:
                    item["metrics"] = raw["metrics"]
                if "timing_met" in raw:
                    item["timing_met"] = raw["timing_met"]
                if name == "physical":
                    text = (ROOT / raw["commands"][-1]["log"]).read_text()
                    counts = re.findall(r"Number of violations\s*=\s*(\d+)", text)
                    item["router_violation_count"] = raw.get("router_violation_count", int(counts[-1]) if counts else None)
                    area = re.search(r"Design area\s+([0-9.]+)\s+u\^2", text)
                    if area:
                        item["reported_cell_area_um2"] = float(area[1])
            except Exception as exc:
                item["status"] = "STALE"
                item["error"] = str(exc)
        elif "error" in raw:
            item["error"] = raw["error"]
        rows[name] = item
    for name, module in (("streamout", "streamout"), ("postroute_timing", "postroute_timing"), ("drc", "check_drc")):
        path = REPORTS / (name + ".json")
        if not path.exists():
            rows[name] = {"status": "NOT_RUN"}
            continue
        raw = json.loads(path.read_text())
        item = {"status": raw["status"], "record_sha256": sha(path),
                "started_utc": raw["started_utc"], "finished_utc": raw.get("finished_utc")}
        if raw["status"] in ("PASS", "DRC_VIOLATIONS"):
            try:
                __import__(module).main(check_only=True)
                for key in ("metrics", "timing_met", "marker_count", "markers_by_category"):
                    if key in raw:
                        item[key] = raw[key]
            except Exception as exc:
                item["status"] = "STALE"
                item["error"] = str(exc)
        elif "error" in raw:
            item["error"] = raw["error"]
        rows[name] = item
    constant_path = REPORTS / "constant_endpoints.json"
    if constant_path.exists():
        raw = json.loads(constant_path.read_text())
        valid = (raw["status"] == "PASS_CONSTANT_ENDPOINT_CLASSIFICATION" and not raw["unresolved"]
                 and raw["reported_endpoints"] == len(raw["constant_endpoints"]))
        fresh = all(sha(ROOT / path) == digest for path, digest in raw["inputs"].items())
        rows["constant_endpoints"] = {"status": "PASS" if valid and fresh else "STALE_OR_UNRESOLVED",
                                      "record_sha256": sha(constant_path),
                                      "reported_endpoints": raw["reported_endpoints"], "unresolved": raw["unresolved"]}
    else:
        rows["constant_endpoints"] = {"status": "NOT_RUN"}
    return rows


def supplemental_record(name,driver,completed_statuses):
    """Verify optional proof/PVT evidence without broadening the TT baseline."""
    path=REPORTS/name
    if not path.exists():return {'status':'NOT_RUN'}
    raw=json.loads(path.read_text())
    result=dict(status=raw['status'],path=path.relative_to(ROOT).as_posix(),sha256=sha(path),
                scope=raw.get('scope'),physical_signoff=False)
    for key in ('assumptions','initial_state_equivalence_proven','partition_count',
                'passed_partition_count','corners','multi_rc','multi_mode'):
        if key in raw:result[key]=raw[key]
    if raw['status'] in completed_statuses:
        command=[sys.executable,'-B',*(['-O'] if sys.flags.optimize else []),str(HERE/driver),'--check']
        verified=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=300)
        if verified.returncode:
            result.update(status='STALE',error=verified.stdout+verified.stderr)
        if sha(path)!=result['sha256']:
            result.update(status='CHANGED_DURING_CHECK')
    return result


def main(write=False):
    # This command is read-only until publication. Reuse each source snapshot
    # across repeated ancestor checks; every artifact/log check still executes.
    original_inputs = common.inputs
    original_sha = common.sha
    cached_sha = command_hash_cache(original_sha)
    common.inputs = lru_cache(maxsize=None)(fast_source_inputs)
    common.sha = cached_sha
    globals()['sha'] = cached_sha
    try:
        rows = collect()
        # Re-enumerate sources before publication. Reusing their first hashes
        # must not hide an edit/addition made while long artifact checks ran.
        for stage in ('rtl', 'synthesis', 'gate', 'physical'):
            if rows[stage]['status'] == 'PASS' and common.inputs(stage) != fast_source_inputs(stage):
                raise ValueError('Sources changed during ASIC audit: ' + stage)
    finally:
        common.inputs = original_inputs
        common.sha = original_sha
        globals()['sha'] = original_sha
        for name in ('streamout', 'postroute_timing', 'check_drc'):
            module = sys.modules.get(name)
            if module is not None and getattr(module, 'sha', None) is cached_sha:
                module.sha = original_sha
    result = {"checked_utc": now(), "scope": "NPU IP educational Nangate45 standard-cell memory baseline",
              "stages": rows, "physical_signoff": False, "tapeout_ready": False,
              "open_gates": ["Foundry PDK and real SRAM decision", "RTL-netlist equivalence proof",
                             "DFT/ATPG and memory test", "Reset/CDC/RDC and constraints review",
                             "Extracted multi-corner STA", "Sign-off DRC/LVS/antenna/IR/EM",
                             "Activity-based workload power"]}
    result['mapping_equivalence']=supplemental_record('eqy_equivalence.json','prove_eqy.py',{'PASS_EQY_PDR'})
    result['library_pvt_timing']=supplemental_record('pvt.json','check_pvt.py',
        {'PASS_THREE_PVT_SAME_RC','TIMING_OPEN_THREE_PVT_SAME_RC'})
    if result['mapping_equivalence']['status']=='PASS_EQY_PDR':
        result['open_gates'][1]='Initial/reset and physical-ECO/DFT equivalence qualification'
    if result['library_pvt_timing']['status']=='PASS_THREE_PVT_SAME_RC':
        result['open_gates'][4]='Extracted multi-RC/multi-mode/reset/test STA qualification'
    result["rtl_to_gds_execution_complete"] = all(rows[name]["status"] == "PASS" for name in
                                                 ("rtl", "synthesis", "gate", "physical", "streamout"))
    result["typical_extracted_timing_met"] = rows["postroute_timing"].get("timing_met", False)
    result["educational_drc_clean"] = rows["drc"]["status"] == "PASS"
    result["router_drc_clean"] = rows["physical"].get("router_violation_count") == 0
    baseline_pass = (all(row["status"] == "PASS" for row in rows.values())
                     and result["router_drc_clean"] and result["typical_extracted_timing_met"])
    result["baseline_status"] = "PASS_EDUCATIONAL_BASELINE" if baseline_pass else "OPEN"
    if write:
        save(REPORTS / "STATUS.json", result)
        lines = ["# ASIC NPU V0 — kết quả thực thi", "", "Rà soát UTC: " + result["checked_utc"], "",
                 "**Phạm vi:** Nangate45 typical, memory bằng standard cell; chưa nghiệm thu ASIC/tapeout.", "",
                 "| Stage | Trạng thái bằng chứng | Record |", "| --- | --- | --- |"]
        for name, row in rows.items():
            lines.append(f"| {name} | {row['status']} | [{name}.json]({name}.json) |")
        synthesis = rows["synthesis"].get("metrics")
        if synthesis:
            lines += ["", f"Tổng hợp: **{synthesis['cell_count']:,} cell**, cell area **{synthesis['cell_area_um2']:.3f} µm²**.",
                      "Cell area là tổng diện tích standard cell, không phải diện tích die hoặc số đo silicon."]
        physical = rows["physical"].get("metrics")
        if physical:
            lines += ["", "Physical timing: `" + json.dumps(physical) + "`.",
                      "Đọc scope/corner/ký sinh trong record; kết quả này chưa thay thế sign-off."]
            lines += ["", "Số vi phạm cuối do router báo: **" + str(rows["physical"].get("router_violation_count")) + "**."]
            if "reported_cell_area_um2" in rows["physical"]:
                lines += ["", "Cell area sau P&R theo báo cáo OpenROAD: **" +
                          str(rows["physical"]["reported_cell_area_um2"]) + " µm²**; không gồm diện tích khoảng trống của core."]
        extracted = rows["postroute_timing"].get("metrics")
        if extracted:
            lines += ["", "Timing với SPEF OpenRCX sau route: `" + json.dumps(extracted) + "`.",
                      "Đây là corner typical và functional steady-state; chưa phải multi-corner sign-off."]
        if rows["streamout"]["status"] == "PASS":
            lines += ["", "Layout: [npu_asic_top.gds](../build/npu_asic_top.gds); đã stream và đọc lại với standard-cell GDS thật."]
            if (REPORTS / "LAYOUT_PREVIEW.png").exists():
                lines += ["", "[Ảnh xem layout từ GDS thật](LAYOUT_PREVIEW.png)."]
        if "marker_count" in rows["drc"]:
            lines += ["", "FreePDK45 DRC markers: **" + str(rows["drc"]["marker_count"]) + "**; chi tiết trong `drc.json` và [`npu_asic_drc_flat.lyrdb`](npu_asic_drc_flat.lyrdb).",
                      "Phân tích các marker antenna và ánh xạ net: [ANTENNA_FINDINGS.md](ANTENNA_FINDINGS.md)."]
        if rows["constant_endpoints"]["status"] == "PASS":
            lines += ["", "Đã phân loại " + str(rows["constant_endpoints"]["reported_endpoints"]) +
                      " endpoint không có timing là tín hiệu hằng bằng tie/buffer/inverter; không còn endpoint chưa phân loại trong danh sách cảnh báo này."]
        lines += ["", "RTL wrapper: 20 vector, 7 reject, 2 recovery và 200 mạng/400 GEMM mỗi mode thường/-O khi record RTL PASS.",
                  "Gate netlist: 20 vector, 7 reject, 2 recovery mỗi mode khi record gate PASS; zero-delay, chưa proof tương đương.",
                  "", "File LVS được cấu hình tham chiếu không có ở revision upstream này; chưa chạy LVS.",
                  "", "Các gate còn mở:", ""] + ["- " + text for text in result["open_gates"]]
        proof=result['mapping_equivalence'];pvt=result['library_pvt_timing']
        lines += ['', 'Supplemental mapping proof: **'+proof['status']+'**.']
        if proof.get('path'):
            lines += ['[EQY/PDR record](eqy_equivalence.json): HDL undef-aware mapping; initial/reset and physical ECO/DFT qualification remain separate.']
        lines += ['', 'Three-library PVT timing: **'+pvt['status']+'**; same routed RC, no multi-RC/multi-mode sign-off.']
        if pvt.get('corners'):
            lines += ['', '| PVT | V | Celsius | Setup WNS ns | Hold WNS ns |', '| --- | ---: | ---: | ---: | ---: |']
            for corner,item in pvt['corners'].items():
                lines.append(f"| {corner} | {item['voltage']} | {item['temperature_c']} | {item['metrics']['setup_wns_ns']} | {item['metrics']['hold_wns_ns']} |")
            lines += ['', '[PVT execution record](pvt.json).']
        (REPORTS / "STATUS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if baseline_pass else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    raise SystemExit(main(args.write))
