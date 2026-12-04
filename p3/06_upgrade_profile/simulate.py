"""Run workload-shaped AXI jobs and DDR-to-DDR im2col on the qualified subsystem (WSL/Linux)."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CIFAR = ROOT / "p3/05_cifar10_vgu"
sys.path.insert(0, str(CIFAR / "qual"))
sys.path.insert(0, str(CIFAR))
import layer_cosim as qual
import reference

COLS = ("total a_pending b_pending compute overlap_a overlap_b collect c_pending "
        "a_bytes b_bytes c_bytes window_a window_b window_c").split()
TM_COLS = "jobs descriptor_cycles owner_cycles r_bus_bytes w_bus_bytes w_payload".split()


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, data):
    path.write_text(data, encoding="utf-8")


def walk(addr, run, *dims):
    pairs = [*dims, *([(1, 0)] * (4-len(dims)))]
    return [addr, run, *(v for pair in pairs for v in pair)]


def make_tme(out, name, x, a, n, pad):
    h, w, cin = x.shape
    width = w + 2*pad - 2
    nt = (n+7)//8
    stride = (a.shape[1]+63)//64*512
    src = np.pad(x, ((pad,pad),(pad,pad),(0,0)))
    inp = out / (name+".src")
    inp.write_bytes(src.tobytes())
    descriptors = []
    for y in range(h+2*pad-2):
        col = 0
        while col < width:
            row = y*width+col
            lane = row % 8
            lanes = min(8-lane,width-col)
            groups = (width-col)//8 if lanes == 8 else 1
            for ky in range(3):
                for kx in range(3):
                    s = 0x10000000 + ((y+ky)*src.shape[1]+col+kx)*cin
                    d = 0x10080000 + (row//8)*nt*stride + ((ky*3+kx)*cin)*8 + lane
                    if cin == 1:
                        sw = walk(s, lanes, (nt,0),(groups,8))
                    else:
                        sw = walk(s, 1, (lanes,cin),(cin,1),(nt,0),(groups,8*cin))
                    dw = walk(d, lanes*cin if lanes==8 else lanes,
                              (1 if lanes==8 else cin,8),(nt,stride),(groups,nt*stride))
                    descriptors.append(" ".join(f"{v:x}" for v in sw+dw))
            col += groups*lanes
    desc = out / (name+".desc")
    write(desc, "\n".join(descriptors)+"\n")
    b = np.zeros((a.shape[1], n), np.int8)
    expected, _ = qual.pack_abi10(a, b)
    return f"{name} {inp} {desc} {src.size} {len(expected)}", expected


def prepare(out):
    graph = json.loads(read(CIFAR/"graph.json"))
    shape = [(l["id"],l["in_hw"],l["cin"],l["cout"],1)
             for l in graph["layers"] if l["op"]=="conv2d"]
    shape += [("fc10", 0, 2048, 10, 0), ("mnconv",28,1,8,0), ("mnfc",0,1352,10,0)]
    rng = np.random.default_rng(20261130)
    model = dict(np.load(CIFAR/"artifacts/int8.npz"))
    legacy_dir = ROOT/"p3/04_trained_workloads/artifacts"
    legacy = json.loads(read(legacy_dir/"cnn.json"))
    cifar_input = rng.integers(-128,128,(1,32,32,3),dtype=np.int8)
    tensors = reference.infer(cifar_input,model,graph["layers"])
    mn_input = np.fromfile(legacy_dir/"validation_i8.bin",dtype=np.int8,count=784).reshape(28,28,1)
    mn_weights = np.array(legacy["conv_weights"]["data"],dtype=np.int8).reshape(8,3,3,1)
    mn_acc = reference.convolution(mn_input[None,...],mn_weights)[0,1:-1,1:-1]
    mn_output = reference.requant(mn_acc,legacy["conv_bias"]["data"],legacy["requant_conv"]["M0"],
                                  legacy["requant_conv"]["S"],True)
    mn_flat = mn_output.reshape(13,2,13,2,8).max(axis=(1,3)).reshape(1,-1)
    jobs, descriptors, expected, packed = [], [], {}, {}
    for layer, h, cin, n, pad in shape:
        is_mnist = layer.startswith("mn")
        if h:
            x = mn_input if is_mnist else tensors[qual.LAYER_INPUT[layer]][0]
            a = qual.im2col(x).reshape(h,h,-1)
            a = (a if pad else a[1:-1,1:-1]).reshape(-1,9*cin)
            line, packed[layer] = make_tme(out, layer, x, a, n, pad)
            descriptors.append(line)
            b = qual.conv_weights(mn_weights if is_mnist else model[layer+".w"])
        else:
            a = mn_flat if is_mnist else tensors["flatten"]
            b = (np.array(legacy["fc_weights"]["data"],dtype=np.int8).reshape(cin,n)
                 if is_mnist else model["fc10.w"])
        m,k = a.shape
        ab,bb = qual.pack_abi10(a,b)
        blob = out/(layer+".bin")
        blob.write_bytes(ab+bb)
        if is_mnist:
            acc = mn_acc.reshape(m,n) if h else mn_flat.astype(np.int32) @ b.astype(np.int32)
        else:
            acc = tensors[layer+".acc"].reshape(m,n)
        tab = out/(layer+".tab")
        write(tab, qual.tables(model,layer,n) if h and not is_mnist else "0\n"*96)
        raw = 13 if is_mnist else 0
        modes = [("raw",raw)]
        if h:
            modes.append(("fused",29) if is_mnist else ("vgu",96))
        for mode,ext in modes:
            name = layer+"_"+mode
            if ext & 0x70:
                logical = mn_output if is_mnist else tensors[layer+".out"]
                expected[name] = qual.vgu_tiles(logical,m,n)
            else:
                g = np.zeros(((m+7)//8*8,(n+7)//8*8),dtype="<i4")
                g[:m,:n] = acc
                expected[name] = g.reshape(-1,8,g.shape[1]//8,8).transpose(0,2,1,3).tobytes()
            jobs.append(f"{name} {m} {n} {k} {ext:x} {len(ab)} {len(bb)} {blob} {tab} {name}.hex")
    write(out/"jobs.txt","\n".join(jobs)+"\n")
    write(out/"descriptors.txt","\n".join(descriptors)+"\n")
    return expected, packed


def replace_one(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Qualification testbench changed at "+old)
    return source.replace(old,new)


def simulate(out):
    out.mkdir(parents=True,exist_ok=False)
    expected, packed = prepare(out)
    srcs = qual.rtl_sources()
    bench = read(srcs[-1])
    # Legacy fixed packing has the same wire span and write-burst geometry as VGU.
    for old,new in [("ext[5] ? 64", "(ext[5] || ext[4]) ? 64"),
                    ("vb_mode = ext[5]", "vb_mode = ext[5] || ext[4]"),
                    ("jobs++;", "print_profile(name); jobs++;"),
                    ("  fj = $fopen", '  if ($value$plusargs("TME=%s", name)) tme_profile(name);\n  fj = $fopen'),
                    ("endmodule", read(HERE/"monitor.svh")+"\nendmodule")]:
        bench = replace_one(bench,old,new)
    srcs[-1] = out/"vgu_layer_tb.sv"
    write(srcs[-1],bench)
    cmd = ["verilator","--binary","--timing","--timescale","1ns/1ps","--assert","-Wno-fatal",
           "-Wno-lint","-Wno-style","--top-module","vgu_layer_tb","-j","4",*map(str,srcs)]
    with (out/"compile.log").open("w",encoding="utf-8") as log:
        subprocess.run(cmd,cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
    result = {}
    for label, switches in (("ideal",[]),("stalled",["+STALL"])):
        run = out/label
        run.mkdir()
        sim = [str(out/"obj_dir/Vvgu_layer_tb"),"+JOBS="+str(out/"jobs.txt"),
               "+TME="+str(out/"descriptors.txt"),*switches]
        with (run/"sim.log").open("w",encoding="utf-8") as log:
            subprocess.run(sim,cwd=run,stdout=log,stderr=subprocess.STDOUT,check=True)
        transcript = read(run/"sim.log")
        if "PASS vgu_layer_tb" not in transcript:
            raise ValueError("Missing simulation completion")
        record = {}
        for rows,tag,keys,gold in (("gemm","PROFILE",COLS,expected),("tme","TME",TM_COLS,packed)):
            record[rows] = {}
            for name,values in re.findall(r"^"+tag+r" (\w+) ([0-9 ]+)$",transcript,re.M):
                record[rows][name] = dict(zip(keys,map(int,values.split()),strict=True))
            if record[rows].keys() != gold.keys():
                raise ValueError("Incomplete "+rows)
            for name,data in gold.items():
                actual = bytes.fromhex(read(run/(name+".hex")))
                if actual != data:
                    raise ValueError(f"{name} data mismatch in {label}")
        result[label] = record
    result["provenance"] = dict(seed=20261130,verilator=subprocess.check_output(
        ["verilator","--version"],text=True).strip(),
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in [*qual.rtl_sources(), HERE/"monitor.svh", Path(__file__).resolve(),
                                 Path(qual.__file__), Path(reference.__file__), CIFAR/"graph.json",
                                 CIFAR/"artifacts/int8.npz", ROOT/"p3/04_trained_workloads/artifacts/cnn.json",
                                 ROOT/"p3/04_trained_workloads/artifacts/validation_i8.bin"]},
        expected_spans_sha256=hashlib.sha256(b"".join(expected.values())).hexdigest())
    write(out/"cycles.json",json.dumps(result,indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    simulate(parser.parse_args().out.resolve())
