"""P1-04 R1 *stage-driven* bridge into P1-03 R1 addressed DDR.

The actual controller.current_action drives every read/write, and is checked
against an independently generated P1-03 plan BEFORE accessing DDR. Golden
GEMM is calculated independently from the streamed MAC model. Not AXI RTL.
"""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
P103=HERE.parent/'03_scratchpad_dma'
if not (P103/'scratchpad_dma_reference.py').is_file():
    raise ImportError(f'P1-03 R1 required at {P103}')
sys.path.insert(0,str(P103))
import scratchpad_dma_reference as mem
from controller_reference import (
    NPUController, JobConfig, program, REG_CONTROL, CTRL_START,
    CTRL_SOFT_RESET, Phase, ErrorCode,
)


def action_identity(a):
    return (a.kind,a.tile,a.chunk,a.addr,a.size)


class ControllerDDRRunner:
    """One action at a time: actual current_action -> SPM/compute/DDR -> complete.

    An injected fault fails a stage without executing it. Reset during an active
    stage stops issuance *after* that stage finishes; results are then invalid.
    """
    def __init__(self, a, b, *, controller=None, bases=(0x100000,0x400000,0x700000)):
        self.m, self.n, self.k=mem.validate_matrix(a,b)
        pa,pb=mem.pack_operands(a,b)
        self.cfg=JobConfig(self.m,self.n,self.k,*bases)
        self.expected_plan=mem.dma_plan(self.m,self.n,self.k,*bases)
        self.golden=mem.pack_logical_c(mem.matmul_golden(a,b),self.m,self.n,self.k)
        self.memory=mem.AddressedDDR(bases[0],pa,bases[1],pb,bases[2],mem.shapes(self.m,self.n,self.k)['c_size'])
        self.sources=(self.memory.image('A'),self.memory.image('B'))
        self.controller=controller if controller is not None else NPUController()
        program(self.controller,self.cfg)
        self.controller.write(REG_CONTROL,CTRL_START)
        if self.controller.phase != Phase.READ_A:
            raise ValueError(f'controller refused job: {self.controller.error_code}')
        self.s=mem.shapes(self.m,self.n,self.k)
        self.acc=None
        self.a_spm=None
        self.b_spm=None
        self.c_spm=None
        self.executed=[]

    def step(self, *, fail=False, reset=False):
        ctrl=self.controller
        act=ctrl.current_action
        if act is None:
            raise ValueError('no action in flight')
        index=ctrl.action_index
        if index>=len(self.expected_plan):
            raise ValueError('controller emitted extra action')
        planned=self.expected_plan[index]
        # Intentionally read *current_action*, not immutable ctrl.actions[index].
        if action_identity(act) != action_identity(planned):
            raise ValueError(f'controller DMA action mismatch at {index}: '
                             f'{action_identity(act)} != {action_identity(planned)}')
        if reset:
            ctrl.write(REG_CONTROL,CTRL_SOFT_RESET)
        if fail:
            ctrl.complete(act.kind,ok=False)
            self.executed.append((action_identity(act),'FAIL'))
            return act
        mi=act.tile//self.s['n_tiles']
        ni=act.tile%self.s['n_tiles']
        m_valid=min(mem.D,self.m-mi*mem.D)
        n_valid=min(mem.D,self.n-ni*mem.D)
        if act.kind=='READ_A':
            if act.chunk==0:
                self.acc=[[0]*mem.D for _ in range(mem.D)]
            self.a_spm=self.memory.read(act.addr,act.size,'A')
        elif act.kind=='READ_B':
            self.b_spm=self.memory.read(act.addr,act.size,'B')
        elif act.kind=='COMPUTE':
            if self.acc is None or self.a_spm is None or self.b_spm is None:
                raise ValueError('compute fired before operand loads')
            mem._mac_chunk(self.acc,self.a_spm,self.b_spm,
                           m_valid,n_valid,min(mem.K_TILE,self.k-act.chunk*mem.K_TILE))
            self.a_spm=self.b_spm=None
        elif act.kind=='COLLECT':
            if self.acc is None:
                raise ValueError('collect without accumulated results')
            self.c_spm=mem._pack_output_tile(self.acc,m_valid,n_valid)
        elif act.kind=='WRITE_C':
            if self.c_spm is None or len(self.c_spm)!=act.size:
                raise ValueError('store without packed results')
            self.memory.write(act.addr,self.c_spm,'C')
            self.c_spm=None
        else:
            raise ValueError(f'unknown controller action {act.kind}')
        ctrl.complete(act.kind,ok=True)
        self.executed.append((action_identity(act),'OK'))
        return act

    def run(self):
        while self.controller.current_action is not None:
            self.step()
        if self.controller.phase!=Phase.DONE:
            raise ValueError(f'job did not complete successfully: {self.controller.phase}')
        if len(self.executed)!=len(self.expected_plan):
            raise ValueError('missing controller actions')
        if self.memory.image('C')!=self.golden:
            raise ValueError('packed DDR C differs from independent logical GEMM')
        if (self.memory.image('A'),self.memory.image('B'))!=self.sources:
            raise ValueError('DMA changed input/weight DDR')
        if len(self.memory.write_log)!=self.s['output_tiles']:
            raise ValueError('DDR C output tile write count differs')
        return self.memory.image('C')
