"""Publish fresh OOC wrapper implementation evidence separately from CPU RTL gates."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import re
import sys

import publish_soc_status as soc

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT/'reports/csr_width_20261021'
ATTEMPT = OUT/'vivado'


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def now(): return datetime.now(timezone.utc).isoformat()
def load(path): return json.loads(path.read_text(encoding='utf-8-sig'))
def save(path, value): path.write_text(json.dumps(value, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
def require(value, reason):
    if not value: raise ValueError(reason)


def integer(value): return f'{value:,}'.replace(',', ' ')


def derive(attempt=None):
    attempt = attempt or ATTEMPT
    execution = load(attempt/'execution.json')
    require(execution['returncode'] == 0, 'Vivado did not finish implementation')
    for path, expected in execution['input_fingerprints'].items():
        require(sha(ROOT/path) == expected, 'Implementation input changed: '+path)
    require(sha(attempt/'invocation.txt') == execution['log_sha256'], 'Invocation log changed')
    result = load(attempt/'implementation.json')
    require(result['part'] == 'xcvu9p-flga2104-2L-e' and result['clock_ns'] == 10.0,
            'Wrong implementation target')
    require((attempt/'npu_platform_routed.dcp').is_file(), 'No routed checkpoint')
    synthesis_attempt = attempt
    log = (synthesis_attempt/'invocation.txt').read_text(encoding='utf-8', errors='replace')
    require("Got license for feature 'Synthesis' and/or device 'xcvu9p'" in log,
            'Synthesis license not confirmed')
    timing = (attempt/'timing.txt').read_text()
    values = None
    tail = timing.split('WNS(ns)', 1)[1]
    for line in tail.splitlines()[:12]:
        fields = line.split()
        if len(fields) >= 12 and all(re.fullmatch(r'-?\d+(?:\.\d+)?', x) for x in fields[:12]):
            values = list(map(float, fields[:12])); break
    require(values is not None, 'Cannot parse design timing summary')
    require(abs(values[0]-result['setup_slack_ns']) < .002 and
            abs(values[4]-result['hold_slack_ns']) < .002, 'Timing report/JSON disagree')
    checks = {name:int(count) for name,count in re.findall(r'checking\s+(\w+)\s+\((\d+)\)', timing)}
    require('no_clock' in checks and 'unconstrained_internal_endpoints' in checks,
            'Timing coverage checks absent')
    route = (attempt/'route_status.txt').read_text()
    route_counts = {}
    for line in route.splitlines():
        match = re.search(r'((?:#|Number) of [A-Za-z /-]+?)\.*\s*:\s*([\d,]+)', line)
        if match: route_counts[match[1].strip()] = int(match[2].replace(',',''))
    require(route_counts, 'Cannot parse route status')
    route_bad = {k:v for k,v in route_counts.items() if
                 any(s in k.lower() for s in ('unrouted','routing errors','partially routed','conflicts'))}
    require(route_bad, 'No route completeness counters found')
    require('# of routable nets' in route_counts and '# of fully routed nets' in route_counts,
            'Route totals absent')
    resource_line = next(line for line in (attempt/'routed_utilization.txt').read_text().splitlines()
                         if re.match(r'\|\s+npu_platform_wrapper\s+\|', line))
    cells = [x.strip() for x in resource_line.split('|')[1:-1]]
    resources = dict(lut=int(cells[2]), ff=int(cells[6]), ramb36=int(cells[7]), dsp=int(cells[10]))
    reasons = []
    if values[0] < 0 or values[2] or values[1] < 0: reasons.append('setup timing')
    if values[4] < 0 or values[6] or values[5] < 0: reasons.append('hold timing')
    if values[8] < 0 or values[10]: reasons.append('pulse width timing')
    if result['drc_errors']: reasons.append('DRC errors')
    if any(route_bad.values()) or route_counts['# of routable nets'] != route_counts['# of fully routed nets']:
        reasons.append('incomplete routing')
    if any(value for name,value in checks.items() if name != 'no_input_delay'):
        reasons.append('timing coverage or combinational loop check')
    if checks.get('no_input_delay', 0) not in (0,1) or (checks.get('no_input_delay') == 1 and
            '1 input port with no input delay but user has a false path constraint' not in timing):
        reasons.append('missing input delay')
    if resources['ramb36'] != 3: reasons.append('SRAM macro count')
    return dict(status='PASS_OOC_TIMING' if not reasons else 'FAIL_OOC_TIMING', attempt=attempt.name,
                reasons=reasons, part=result['part'], clock_ns=result['clock_ns'],
                setup_slack_ns=values[0], setup_total_negative_slack_ns=values[1],
                setup_failing_endpoints=int(values[2]), hold_slack_ns=values[4],
                hold_total_negative_slack_ns=values[5], hold_failing_endpoints=int(values[6]),
                pulse_width_slack_ns=values[8], pulse_width_failing_endpoints=int(values[10]),
                drc_errors=result['drc_errors'], timing_coverage=checks,
                route_counts=route_counts, resources=resources,
                scope='Standalone wrapper OOC, 1 ns boundary input/output budget; not full Cheshire or board sign-off',
                external_reset_false_path=True,
                clock_source_caveat='OOC HD.CLK_SRC/external clock tree is not pinned to a full-SoC placed buffer')


def run():
    from csr_width.publish import run as publish_latest
    return publish_latest()


def check():
    from csr_width.publish import check as check_latest
    return check_latest()


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--run',action='store_true');group.add_argument('--check',action='store_true')
    args=parser.parse_args()
    run() if args.run else check()
