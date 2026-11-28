"""Synchronize parent README status, next-step links and the known draft overview.

Use: python sync_parent_readmes.py --project-root /path/to/NPU_SoC_P0_Starter_Kit
Preserves unrelated text, fenced code, links, line endings and original backups.
"""
import argparse
from pathlib import Path
import re

STATUS = 'R1 — Python verified (29/29 tests; AXI/RTL pending)'
NEXT = 'P1-04 — CSR, Controller & Interrupt'
BAD_STATUS = re.compile(r'(?i)(chưa\s+triển\s+khai|chưa\s+có\s+thiết\s+kế|not\s+(?:started|implemented|done)|not\s+yet|to\s+do|todo|pending|planned|chưa\s+bắt\s+đầu)')
P103 = re.compile(r'(?i)P1[-_ ]?03\b')
NEXT_PATTERN = re.compile(r'(?i)(next(?:\s+step)?|tiếp\s+theo)')
DRAFT_RANGE = re.compile(
    r'(?i)P1[-_ ]?03(?=\s+đến\s+P1[-_ ]?05\s+hiện\s+chỉ\s+có\s+README\s+định\s+hướng)'
)
NEXT_LINE = re.compile(
    r'(?i)^(\s*(?:[-*]\s+)?(?:\*\*)?(?:next(?:\s+step)?|tiếp\s+theo)'
    r'(?:\*\*)?\s*:\s*)(.*)$'
)
LINK = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')


def _table_status(line):
    cells = line.split('|')
    populated = [i for i, cell in enumerate(cells) if cell.strip()]
    if len(populated) < 3 or not P103.search(cells[populated[0]]):
        return line
    index = populated[-1]
    status = cells[index]
    if STATUS not in status and (BAD_STATUS.search(status) or NEXT_PATTERN.search(status)):
        leading = status[:len(status) - len(status.lstrip())]
        trailing = status[len(status.rstrip()):]
        cells[index] = leading + STATUS + trailing
    return '|'.join(cells)


def _next_step(line):
    match = NEXT_LINE.match(line)
    if not match or not P103.search(match[2]):
        return line
    target = match[2]
    links = list(LINK.finditer(target))
    if links:
        # A next-step link must retain a destination pointing to the new phase.
        def replace_link(link):
            label, path = link.groups()
            if P103.search(label) and '03_scratchpad_dma' in path:
                return '[' + NEXT + '](' + path.replace(
                    '03_scratchpad_dma', '04_control_csr_integration'
                ) + ')'
            return link[0]
        return match[1] + LINK.sub(replace_link, target)
    return match[1] + NEXT


def rewrite(markdown):
    lines = []
    fence = None
    for line in markdown.splitlines(keepends=True):
        body = line.rstrip('\r\n')
        ending = line[len(body):]
        stripped = body.lstrip()
        if stripped.startswith(('```', '~~~')):
            marker = stripped[:3]
            if fence is None:
                fence = marker
            elif fence == marker:
                fence = None
            lines.append(line)
            continue
        if fence is not None:
            lines.append(line)
            continue
        # Table rows have precedence: a status cell may itself say "next step".
        if stripped.startswith('|'):
            body = _table_status(body)
        else:
            body = DRAFT_RANGE.sub('P1-04', body)
            body = _next_step(body)
        lines.append(body + ending)
    out = ''.join(lines)
    if '<!-- P1-03-R1-STATUS -->' not in out and not any(
        P103.search(line) and 'R1 — Python verified' in line for line in out.splitlines()
    ):
        newline = '\r\n' if '\r\n' in markdown else '\n'
        out += newline.join(('', '<!-- P1-03-R1-STATUS -->',
                             'P1-03 — Scratchpad & DMA: ' + STATUS,
                             'Next: ' + NEXT, ''))
    return out, out != markdown


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--project-root', required=True, type=Path)
    args = ap.parse_args()
    root=args.project_root.resolve()
    if not (root/'p1'/'03_scratchpad_dma').is_dir():
        raise SystemExit(f'Not an expected NPU project root: {root}')
    for f in (root/'README.md',root/'p1'/'README.md'):
        if not f.is_file():
            print(f'SKIP (not found): {f}')
            continue
        original_bytes=f.read_bytes()
        original=original_bytes.decode('utf-8')
        updated,changed=rewrite(original)
        if changed:
            backup=f.with_name(f.name+'.p103-r1.bak')
            if not backup.exists():
                backup.write_bytes(original_bytes)
            f.write_bytes(updated.encode('utf-8'))
            print(f'UPDATED (backup: {backup.name}): {f}')
        else:
            print(f'ALREADY CURRENT: {f}')

if __name__=='__main__':
    main()
