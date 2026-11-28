"""Reproduce logical DMA/compute budgets; no clock frequency or hardware claim."""
import argparse
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'02_compute_timing_feeder'))
from compute_timing_reference import expected_cycles
from axi_dma_reference import ByteMemory,DMASession,protocol_trace_check

WORKLOADS=((1,10,1352),(676,8,9),(32,16,128),(64,64,64))


def make_report():
    memory=ByteMemory()
    a=bytes(range(256))*2
    memory.add(0x10000,a,False)
    memory.add(0x20000,a[::-1],False)
    memory.add(0x30000,bytes(256))
    reads=[]
    for kind,base,expected in (('READ_A',0x10000,a),('READ_B',0x20000,a[::-1])):
        session=DMASession(kind,base,512,memory)
        if session.run()!=expected:
            raise RuntimeError('transport data mismatch')
        protocol_trace_check(session.trace)
        reads.append(session.cycles)
    write=DMASession('WRITE_C',0x30000,256,memory,payload=bytes(range(256)))
    write.run()
    if not write.succeeded or memory.read(0x30000,256)!=bytes(range(256)):
        raise RuntimeError('write mismatch')
    protocol_trace_check(write.trace)
    cases=[]
    for m,n,k in WORKLOADS:
        tiles=((m+7)//8)*((n+7)//8)
        chunks=(k+63)//64
        internal=expected_cycles(m,n,k)
        dma=tiles*(sum(reads)*chunks+write.cycles)
        cases.append({'shape':f'{m}x{n}x{k}','output_tiles':tiles,'k_chunks':chunks,
                      'p2_02_compute_collector':internal,'p2_03_dma_no_stall':dma,'serial_subtotal':internal+dma})
    return {'status':'R1 MAS/Python behavioral model','read_512_cycles':reads[0],
            'write_256_cycles':write.cycles,'cases':cases,
            'caveat':'Independent AW/W; page-aligned bases; instantaneous target memory, no extra latency; excludes CSR/dispatch/software; not measured SoC/RTL timing'}


def report_bytes():
    return (json.dumps(make_report(),indent=2)+'\n').encode('utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=HERE/'reports')
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    target=args.out/'P2_03_PERF_REPORT.json'
    expected=report_bytes()
    if args.check:
        if not target.is_file() or target.read_bytes()!=expected:
            parser.exit(1,'Stale/missing report: '+str(target)+'\n')
        print('P2-03 report verified')
    else:
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(expected)
        print('P2-03 report generated: '+str(target))


if __name__=='__main__':
    main()
