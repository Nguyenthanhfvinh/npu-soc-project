"""Prove RTL versus the pinned Nangate45 synthesis netlist at matched points.

No simulation result or proof timeout is accepted as equivalence. This checks
the functional synthesis mapping; it does not cover DFT or physical ECOs.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
from common import ROOT, HERE, BUILD, REPORTS, LIB, check, now, require, save, sha
import common
from summarize import fast_source_inputs

INDUCTION_DEPTH = 1
DIRECT_DEPTH = 2


def partition_tcl(points_path, batch_size=32):
    require(1 <= batch_size <= 1024, 'Invalid proof partition size')
    # equiv_simple imports its own complete cone, including shared nodes.
    # Do not use -short: asymmetric state recoding can lose needed relations.
    # equiv_induct imports ONLY selected cells (Yosys 0.52). Its overlapping
    # cones retain attached matched-point boundaries as induction hypotheses.
    # A final full-design assertion is mandatory after restoring selection.
    # https://github.com/YosysHQ/yosys/blob/fee39a3284c90249e1d9684cf6944ffbbcbb8f90/passes/equiv/equiv_induct.cc
    return r'''yosys select -write @POINTS@ {t:$equiv}
set proof_fp [open @POINTS@ r]
set proof_text [string trim [read $proof_fp]]
close $proof_fp
if {$proof_text eq ""} {error "No equivalence points selected"}
set proof_points [lsort -unique [split $proof_text "\n"]]
set proof_total [llength $proof_points]
puts "EQUIV_PARTITION_POINTS $proof_total"
for {set proof_start 0} {$proof_start < $proof_total} {incr proof_start @BATCH@} {
    set proof_group [lrange $proof_points $proof_start [expr {$proof_start + @BATCH@ - 1}]]
    puts "EQUIV_DIRECT_PARTITION_START $proof_start / $proof_total"
    yosys select {*}$proof_group
    yosys equiv_simple -undef -nogroup -seq @DIRECT_DEPTH@
}
for {set proof_start 0} {$proof_start < $proof_total} {incr proof_start @BATCH@} {
    set proof_group [lrange $proof_points $proof_start [expr {$proof_start + @BATCH@ - 1}]]
    puts "EQUIV_PARTITION_START $proof_start / $proof_total"
    yosys select -set proof_targets {*}$proof_group
    yosys select -set proof_cone @proof_targets %ci {%ci*:-$equiv}
    yosys select -set proof_boundaries @proof_cone %x {t:$equiv} %i
    yosys select @proof_cone @proof_boundaries
    yosys equiv_induct -undef -seq @DEPTH@
}
yosys select *
'''.replace('@POINTS@', '{' + str(points_path) + '}').replace('@BATCH@', str(batch_size)).replace('@DEPTH@', str(INDUCTION_DEPTH)).replace('@DIRECT_DEPTH@', str(DIRECT_DEPTH))


def main(check_only=False, timeout=1800, memory_limit_mb=6144, batch_size=32):
    original_inputs = common.inputs
    try:
        common.inputs = fast_source_inputs
        check('synthesis')
    finally:
        common.inputs = original_inputs
    folder = BUILD / 'equivalence'
    rtl = [*sorted((ROOT / 'p4/rtl').glob('*.sv')), HERE / 'rtl/npu_asic_top.sv']
    netlist = BUILD / 'npu_asic_mapped.v'
    binary = shutil.which('yosys')
    require(binary is not None, 'Native Yosys binary is missing')
    paths = [Path(__file__), HERE / 'common.py', HERE / 'summarize.py', LIB, netlist,
             REPORTS / 'synthesis.json', *rtl]
    inputs = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    inputs[str(Path(binary).resolve())] = sha(binary)
    record_path = REPORTS / 'equivalence.json'
    if check_only:
        row = json.loads(record_path.read_text())
        require(row['status'] == 'PASS' and row['inputs'] == inputs, 'Equivalence proof missing/stale')
        require(row['returncode'] == 0, 'Equivalence solver did not complete')
        for path, digest in row['artifacts'].items():
            require(sha(ROOT / path) == digest, 'Equivalence artifact changed: ' + path)
        print('RTL to synthesized Nangate45 mapping equivalence PASS; physical ECO/DFT excluded')
        return
    folder.mkdir(exist_ok=True)
    if record_path.exists():
        previous = json.loads(record_path.read_text())
        archive = REPORTS / 'equivalence_attempts' / sha(record_path)
        archive.mkdir(parents=True, exist_ok=True)
        if (archive / 'record.json').exists():
            require(sha(archive / 'record.json') == sha(record_path), 'Proof archive changed')
        if not (archive / 'record.json').exists():
            shutil.copy2(record_path, archive / 'record.json')
            locations = {}
            for name, digest in previous['artifacts'].items():
                source = ROOT / name
                require(sha(source) == digest, 'Prior proof artifact changed: ' + name)
                target = archive / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
                locations[name] = str(target.relative_to(ROOT))
            save(archive / 'artifact_locations.json', locations)
    script = folder / 'prove.ys'
    partitions = folder / 'partitions.tcl'
    points = folder / 'equivalence_points.txt'
    gold_script, gate_script = folder/'prepare_gold.ys', folder/'prepare_gate.ys'
    gold_il, gate_il = folder/'gold.il', folder/'gate.il'
    gold_log, gate_log = REPORTS/'equivalence_gold.log', REPORTS/'equivalence_gate.log'
    log = REPORTS / 'equivalence.log'
    # Previous evidence was verified and archived above. Do not attribute an
    # old solver log or RTLIL snapshot to a new failed frontend invocation.
    for output in (log, points, gold_il, gate_il, gold_log, gate_log):
        output.unlink(missing_ok=True)
    partitions.write_text(partition_tcl(points, batch_size))
    # Separate frontends release synthesis/parser memory before SAT starts.
    gold_script.write_text('\n'.join([
        'read_verilog -sv -DSYNTHESIS ' + ' '.join(map(str, rtl)),
        'hierarchy -check -top npu_asic_top',
        'synth -top npu_asic_top -flatten -noabc',
        'async2sync', 'opt_clean', 'rename npu_asic_top gold', f'write_rtlil {gold_il}', ''
    ]))
    gate_script.write_text('\n'.join([
        f'read_liberty -ignore_miss_func -ignore_miss_dir {LIB}',
        f'read_verilog {netlist}', 'hierarchy -check -top npu_asic_top',
        'proc', 'flatten', 'opt', 'async2sync', 'opt_clean',
        'hierarchy -check -top npu_asic_top', 'rename npu_asic_top gate', f'write_rtlil {gate_il}', ''
    ]))
    script.write_text('\n'.join([
        f'read_rtlil {gold_il}', f'read_rtlil {gate_il}',
        'equiv_make gold gate equiv', 'hierarchy -top equiv',
        'equiv_struct',
        f'tcl {partitions}',
        'select *',
        'equiv_status -assert', ''
    ]))
    row = dict(status='RUNNING', started_utc=now(), inputs=inputs,
               scope='Yosys per-point direct SAT and overlapping-cone matched-point temporal induction after async2sync on both sides; '
                     'functional synthesis mapping under aligned state, not physical ECO/scan or timing sign-off',
               assumptions=[f'Corresponding matched state/output points are aligned for {INDUCTION_DEPTH} cycle(s); '
                            'this proof does not establish initial/reset synchronization',
                            'Overlapping partition boundaries retain matched equivalence hypotheses; '
                            'every equivalence point must pass the final whole-design assertion'],
               initial_state_equivalence_proven=False,
               partition_size=batch_size,
               physical_signoff=False, returncode=None, preparation_commands=[], artifacts={})
    row['yosys_binary_sha256'] = sha(binary)
    row['yosys_version'] = subprocess.check_output([binary, '-V'], text=True).strip()
    row['command'] = [binary, '-Q', '-T', '-s', str(script)]
    row['memory_limit_mb'] = memory_limit_mb
    def limit_memory():
        import resource
        size = memory_limit_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (size, size))
    save(record_path, row)
    try:
        for label, prepare_script, prepare_log in (
                ('gold', gold_script, gold_log), ('gate', gate_script, gate_log)):
            started = now()
            command = [binary, '-Q', '-T', '-s', str(prepare_script)]
            with prepare_log.open('w') as stream:
                prepared = subprocess.run(command, cwd=ROOT, stdout=stream,
                    stderr=subprocess.STDOUT, timeout=min(timeout, 600), preexec_fn=limit_memory)
            row['preparation_commands'].append(dict(label=label, command=command,
                started_utc=started, finished_utc=now(), returncode=prepared.returncode,
                log=prepare_log.relative_to(ROOT).as_posix(), log_sha256=sha(prepare_log)))
            row['returncode'] = prepared.returncode
            require(prepared.returncode == 0, 'Equivalence frontend failed: ' + label)
        row['returncode'] = None
        with log.open('w') as stream:
            result = subprocess.run(row['command'], cwd=ROOT,
                                    stdout=stream, stderr=subprocess.STDOUT, timeout=timeout,
                                    preexec_fn=limit_memory)
        row['returncode'] = result.returncode
        require(result.returncode == 0, 'Unproved synthesis equivalence; inspect equivalence.log')
        proof_log = log.read_text()
        require('Equivalence successfully proven!' in proof_log, 'Solver success marker absent')
        require('No SAT model available' not in proof_log, 'Unsupported cells in proof model')
        total = re.search(r'EQUIV_PARTITION_POINTS (\d+)', proof_log)
        require(total is not None and int(total[1]) > 0, 'No complete equivalence point inventory')
        row['equivalence_points'] = int(total[1])
        after = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
        after[str(Path(binary).resolve())] = sha(binary)
        require(inputs == after, 'Proof input changed')
        row['status'] = 'PASS'
    except subprocess.TimeoutExpired as exc:
        row.update(status='FAIL', returncode=124, error=str(exc))
        raise
    except Exception as exc:
        row.update(status='FAIL', error=str(exc))
        raise
    finally:
        row['finished_utc'] = now()
        row['artifacts'] = {p.relative_to(ROOT).as_posix(): sha(p)
                            for p in (script, log, partitions, points, gold_script, gate_script,
                                      gold_il, gate_il, gold_log, gate_log) if p.exists()}
        save(record_path, row)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--timeout', type=int, default=1800)
    parser.add_argument('--memory-limit-mb', type=int, default=6144)
    parser.add_argument('--batch-size', type=int, default=32)
    args = parser.parse_args()
    main(args.check, args.timeout, args.memory_limit_mb, args.batch_size)
