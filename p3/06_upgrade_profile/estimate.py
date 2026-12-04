"""Source-level work counts and conditional Amdahl envelopes. Times in microseconds per image."""
import argparse
import csv
import itertools
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BOARD = ROOT/"fpga/zedboard/reports/board_run/demo_20261120_144217_board"
MODES = ("cifar_raw","cifar_vgu","mnist_raw","mnist_fused")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def calibration():
    with (BOARD/"results.csv").open(encoding="utf-8",newline="") as f:
        rows = list(csv.DictReader(f))
    summary = read(BOARD/"summary.json")
    if len(rows) != 10000 or summary["flags"] != 7 or summary["pl_clock_mhz"] != 100:
        raise ValueError("Unexpected calibration record")
    res = {}
    for net in ("cnn","mlp"):
        pl = mean(int(r[net+"_pl_cyc"])/100 for r in rows)
        e2e = mean(float(r[net+"_npu_us"]) for r in rows)
        if abs(e2e-summary[net]["avg_npu_path_us"]) > .01 or abs(pl-summary[net]["avg_pl_us"]) > .0001:
            raise ValueError("CSV and full precision summary disagree")
        res[net] = [summary[net]["avg_npu_path_us"], pl, summary[net]["avg_npu_path_us"]-pl]
    return res


def source_counts():
    graph = read(ROOT/"p3/05_cifar10_vgu/graph.json")
    layers = graph["layers"]
    rows = {}
    for i,l in enumerate(layers):
        if l["op"] != "conv2d":
            continue
        h,c,n = l["in_hw"],l["cin"],l["cout"]
        k,m = 9*c,h*h
        nt = (n+7)//8
        zero = m//8*((k+63)//64)*512
        valid = (3*h-2)**2*c
        rows[l["id"]] = dict(shape=[m,n,k],source_bytes=m*c,source_loads=valid,
            valid_stores=valid,neighbor_tests=9*m,tile_zero_B=zero,tile_copy_B=zero*nt,
            scratch_words=m//8*nt*k,values=m*n,
            pooled=m*n//4 if layers[i+1]["op"]=="maxpool2d" else 0)
    rows["fc10"] = dict(shape=[1,10,2048],source_loads=2048,valid_stores=2048,
                         tile_zero_B=16384,tile_copy_B=32768)
    rows["mnconv"] = dict(shape=[676,8,9],source_bytes=784,source_loads=6084,
        or_shift_pairs=6084,word_stores=765,scratch_words=765,values=5408,pooled=1352)
    rows["mnfc"] = dict(shape=[1,10,1352],word_stores=1352,copy_B=10816)
    return rows


def units(rows,mode,u,q):
    """Bulk cached and uncached eight-byte accesses cost 1 and u relative units."""
    vgu = mode.endswith(("vgu","fused"))
    cifar = mode.startswith("cifar")
    output = {}
    for name,r in rows.items():
        if cifar == name.startswith("mn"):
            continue
        m,n,k = r["shape"]
        t = dict(pack=0,unpack=0,requant=0,pool=0,fc_pack=0,head=0,extra_cfg=0)
        if cifar:
            pack = 2*r["source_loads"] + r["tile_zero_B"]/8 + (1+u)*r["tile_copy_B"]/8
            if name == "fc10":
                t["fc_pack"] = pack
                t["head"] = 10*(u+3)
            else:
                t["pack"] = pack + r["neighbor_tests"] + 2*m
                t["pool"] = 8*r["pooled"]
                if vgu:
                    t["extra_cfg"] = 3*n*2*u
                    t["unpack"] = m*n*(1+u)/8
                else:
                    t["unpack"] = m*n*(u+1)
                    t["requant"] = m*n*q
        elif name == "mnconv":
            t["pack"] = 3*r["source_loads"]+u*r["word_stores"]
            t["unpack"] = (5440 if vgu else 21760)*(1+u)/8
            t["pool"] = 7*r["pooled"]
            t["requant"] = 0 if vgu else q*r["pooled"]
            # The fused path restores EXT_CTRL before FC.
            t["extra_cfg"] = 4*u if vgu else 0
        else:
            t["fc_pack"] = r["word_stores"]+(1+u)*r["copy_B"]/8
            t["head"] = 10*(u+2)+9
        output[name] = t
    return output


def evaluate(mode,DDR,rows,cal,u,q,fixed):
    base_units = units(rows,"mnist_raw",u,q)
    scale = (cal["cnn"][2]-2*fixed)/sum(sum(t.values()) for t in base_units.values())
    cpu = {k:{s:v*scale for s,v in t.items()} for k,t in units(rows,mode,u,q).items()}
    for t in cpu.values():
        t["launch_drain_misc"] = fixed
    cifar = mode.startswith("cifar")
    packed = mode.endswith(("vgu","fused"))
    raw_mn = DDR["mnconv_raw"]["total"]+DDR["mnfc_raw"]["total"]
    cyc_us = .01 if cifar else cal["cnn"][1]/raw_mn
    jobs = {}
    for k in cpu:
        suffix = mode.split("_")[1] if k not in ("fc10","mnfc") else "raw"
        jobs[k] = DDR[k+"_"+suffix]
    conv = [k for k in jobs if "conv" in k]
    pool = [k for k in conv if rows[k]["pooled"]]
    total = sum(sum(t.values()) for t in cpu.values())+cyc_us*sum(j["total"] for j in jobs.values())
    src = sum(rows[k]["source_bytes"] for k in conv)
    b_arm = sum(cpu[k]["pack"] for k in conv)
    b_window = sum(jobs[k]["window_a"] for k in conv)
    b_save = b_arm + b_window*cyc_us
    # C emits compact pool1 for cached staging; pool2 directly emits the existing FC operand.
    new_write = 36864 if cifar else 10816
    fc = "fc10" if cifar else "mnfc"
    c_arm = sum(cpu[k]["unpack"]+cpu[k]["pool"] for k in pool) + cpu[fc]["fc_pack"]
    c_window = sum(jobs[k]["window_c"] for k in pool)
    # Old windows are scaled to archived PL time for MNIST. The physical lower
    # bound on new writes is one beat per 100 MHz cycle in both networks.
    peak_us_per_beat = 0.01
    c_save = c_arm + c_window*cyc_us - new_write/8*peak_us_per_beat if packed else 0
    def envelope(saved):
        return dict(saving_us=saved, fraction=saved/total, speedup=total/(total-saved))
    layouts = {}
    if packed:
        compact = sum(rows[k]["pooled"] for k in pool)
        affected, write_bytes = pool, compact
        eliminated = c_arm - cpu[fc]["fc_pack"]
        layouts_to_price = [("compact", affected, write_bytes, eliminated),
                            ("compact_then_packed_fc", pool, new_write, c_arm)]
        if cifar:
            # Producer writes the next layer's full ABI 1.0 operand to DDR.
            layouts_to_price += [
                ("packed_after_pool", pool, rows["conv3"]["tile_copy_B"] + rows[fc]["tile_copy_B"],
                 c_arm + cpu["conv3"]["pack"]),
                ("packed_after_all", conv, sum(rows[k]["tile_copy_B"] for k in [*conv[1:], fc]),
                 c_arm + sum(cpu[k]["pack"] for k in conv[1:])
                 + sum(cpu[k]["unpack"] for k in conv if k not in pool))]
        for layout, affected, write_bytes, eliminated in layouts_to_price:
            old_window = sum(jobs[k]["window_c"] for k in affected)
            beats = (write_bytes + 7)//8
            saved = eliminated + old_window*cyc_us - beats*peak_us_per_beat
            layouts[layout] = dict(**envelope(saved), arm_us=eliminated, old_window_cycles=old_window,
                                   new_write_bytes=write_bytes, min_write_beats=beats,
                                   hp0_B_saved=sum(jobs[k]["c_bytes"] for k in affected)-write_bytes)
    return dict(baseline_us=total,arm_us=cpu,pl_us=sum(j["total"] for j in jobs.values())*cyc_us,
                b=dict(**envelope(b_save),arm_us=b_arm,window_cycles=b_window,
                       hp0_B_saved=sum(jobs[k]["a_bytes"] for k in conv)-src,
                       fill_words=sum(rows[k]["scratch_words"] for k in conv),
                       input_beats=src/8,staging_copy_us=(1+u)*src/8*scale),
                c=dict(**envelope(c_save),arm_us=c_arm if packed else 0,
                       window_cycles=c_window if packed else 0,
                       hp0_B_saved=sum(jobs[k]["c_bytes"] for k in pool)-new_write if packed else 0,
                       scan_cycles=sum(rows[k]["values"] for k in pool)/2 if packed else 0,
                       write_beats=new_write/8 if packed else 0,
                       pool1_copy_us=(1+u)*4096/8*scale if cifar and packed else 0),
                c_layouts=layouts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycles",type=Path,default=HERE/"cycles.json")
    args = parser.parse_args()
    cycles = read(args.cycles)
    c,r = calibration(),source_counts()
    half_job = c["mlp"][2]/4
    summary = {}
    for mode in MODES:
        center = evaluate(mode,cycles["stalled"]["gemm"],r,c,4,8,half_job)
        sweep = [evaluate(mode,cycles[ddr]["gemm"],r,c,u,q,fixed)
                 for ddr,u,q,fixed in itertools.product(("ideal","stalled"),(2,8),(4,16),(0,2*half_job))]
        center["scenario_range"] = {key:[min(vals),max(vals)] for key,vals in {
            "baseline_us":[s["baseline_us"] for s in sweep],
            "b_speedup":[s["b"]["speedup"] for s in sweep],
            "c_speedup":[s["c"]["speedup"] for s in sweep]}.items()}
        summary[mode] = center
    print(json.dumps(dict(board=c,counts=r,estimates=summary),indent=2))


if __name__ == "__main__":
    main()
