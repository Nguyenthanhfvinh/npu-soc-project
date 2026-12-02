"""Exercise the shipping CIFAR WG selection predicate on legal and unsupported metadata."""

import argparse
from pathlib import Path
import re
import subprocess

BASELINE = Path(__file__).resolve().parents[2]/"05_cifar10_vgu/raw_baseline/baseline.c"
TRIALS = r"""
int main(int argc, char **argv) {
    static const uint32_t scale = 0x40000000;
    struct trial {
        const char *label;
        unsigned hw, cin, n, k, m;
        int enabled, want;
    } cases[] = {
        {"valid_same", 32, 3, 16, 27, 1024, 1, 1},
        {"explicit_off", 32, 3, 16, 27, 1024, 0, 0},
        {"non3x3", 32, 3, 16, 9, 1024, 1, 0},
        {"narrow", 7, 3, 16, 27, 49, 1, 0},
        {"bad_m", 32, 3, 16, 27, 1023, 1, 0},
        {"rowcap", 32, 33, 16, 297, 1024, 1, 0},
        {"oversized_m", 33, 1, 8, 9, 1089, 1, 0},
    };
    int failed = 0;
    (void)argv;
    for (unsigned idx = 0; idx < sizeof(cases)/sizeof(*cases); idx++) {
        const struct trial t = cases[idx];
        g_wg = t.enabled;
        const struct layer l = { .hw=t.hw, .cin=t.cin, .n=t.n, .k=t.k, .m=t.m, .m0=&scale };
        int want = t.want ^ (argc > 1 && idx == 0);
        int got = use_wg(&l) != 0;
        printf("%s want=%d got=%d %s\n", t.label, want, got, want == got ? "PASS" : "FAIL");
        failed += want != got;
    }
    return failed != 0;
}
"""


def run(build, compiler):
    build.mkdir(parents=True,exist_ok=True)
    text=BASELINE.read_text(encoding="utf-8")
    fragments=[]
    for pattern in (r"struct layer \{.*?\};", r"static unsigned groups8\(.*?\}",
                    r"static int use_wg\(.*?\n\}"):
        fragments.append(re.search(pattern,text,re.S)[0])
    source=build/"probe.c"
    exe=build/"probe.exe"
    source.write_text("#include <stdint.h>\n#include <stdio.h>\nstatic int g_wg;\n"+
                      "\n".join(fragments)+"\n"+TRIALS,encoding="utf-8")
    build_job=subprocess.run([compiler,"-std=c17","-Wall","-Wextra","-Werror",str(source),"-o",str(exe)],
                             cwd=build,capture_output=True,encoding="utf-8")
    (build/"compile.log").write_text(build_job.stdout+build_job.stderr,encoding="utf-8")
    if build_job.returncode:
        return build_job.returncode
    runs={}
    for label,extra in (("positive",()),("negative",("control",))):
        result=subprocess.run([str(exe),*extra],cwd=build,capture_output=True,encoding="utf-8")
        (build/f"{label}.log").write_text(result.stdout+result.stderr,encoding="utf-8")
        print(f"{label}: exit={result.returncode}\n{result.stdout}",end="")
        runs[label]=result
    control=runs["negative"]
    if control.returncode != 1 or "valid_same want=0 got=1 FAIL" not in control.stdout:
        return 1
    return runs["positive"].returncode


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--compiler",default="gcc")
    args=parser.parse_args()
    raise SystemExit(run(args.out.resolve(),args.compiler))
