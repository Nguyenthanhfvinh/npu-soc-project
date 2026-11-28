"""Installed P2-01 controller -> P2-03 AXI beats -> P2-02 compute/collector.

P1-03 supplies independent packing, address plan and golden C. The transport
memory is authoritative: successful reads alone commit A/B, actual collector
bytes drive WDATA, and accepted AXI writes change the C image checked by run().
"""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'02_compute_timing_feeder'))
from controller_compute_integration import TimingDDRRunner, CSRController, Completion, p, action_identity, TileWave
from axi_dma_reference import ByteMemory, DMASession, Signals, SLVERR, protocol_trace_check


class ImageMemory(ByteMemory):
    def __init__(self, images):
        super().__init__()
        self.images = {}
        for name,base,data in images:
            self.add(base,data,writable=name=='C')
            self.images[name] = (base,len(data))

    def image(self, name):
        base,size = self.images[name]
        data,offset = self._locate(base,size)
        return bytes(data[offset:offset+size])


class AXIGEMMRunner(TimingDDRRunner):
    def __init__(self,a,b,*,controller,bases=(0x100000,0x400000,0x700000),
                 dma_policy=None,dma_faults=None,compute_stalls=None):
        if dma_policy is not None and not callable(dma_policy):
            raise ValueError('dma_policy must be callable(session, local_cycle)')
        if dma_faults is not None and not isinstance(dma_faults,dict):
            raise ValueError('dma_faults must map action index to injections')
        super().__init__(a,b,controller=controller,bases=bases,stall_by_chunk=compute_stalls)
        self.memory = ImageMemory([(name,base,self.memory.image(name)) for name,base in zip(('A','B','C'),bases)])
        self.dma_policy = dma_policy
        self.dma_faults = {} if dma_faults is None else dict(dma_faults)
        if any(type(i) is not int or not 0 <= i < len(self.expected_plan) or
               self.expected_plan[i].kind not in ('READ_A','READ_B','WRITE_C') or
               not isinstance(fault,dict) or set(fault)-{'r_error','b_error','rlast_override'}
               for i,fault in self.dma_faults.items()):
            raise ValueError('invalid DMA injection action/fields')
        self.dma_cycles = 0
        self.sessions = []
        self._active_dma = None
        self._dma_action = None

    @property
    def modeled_cycles(self):
        return self.internal_cycles+self.dma_cycles

    def begin_dma(self, *, inject_failure=False):
        if type(inject_failure) is not bool:
            raise ValueError('inject_failure must be bool')
        action,command = self._command()
        if action.kind not in ('READ_A','READ_B','WRITE_C') or self._active_dma is not None or self._active_compute is not None:
            raise ValueError('no new DMA command')
        payload = self.c_spm if action.kind=='WRITE_C' else None
        faults = dict(self.dma_faults.get(self.controller.action_index,{}))
        if inject_failure:
            faults['b_error' if action.kind=='WRITE_C' else 'r_error'] = {0:SLVERR} if action.kind=='WRITE_C' else {(0,0):SLVERR}
        session = DMASession(action.kind,action.addr,action.size,self.memory,payload=payload,**faults)
        if command.clear_acc:
            self.wave = TileWave(command.m_valid,command.n_valid)
            self.acc = self.wave.acc
            self.internal_cycles += 1
        self._active_dma,self._dma_action = session,action
        self.sessions.append(session)
        self.commands.append(command)

    def tick_dma(self,pins=Signals()):
        if self._active_dma is None:
            raise ValueError('no accepted DMA')
        action,_ = self._command()
        if action != self._dma_action:
            raise ValueError('DMA ownership changed')
        session = self._active_dma
        if session.complete and not session.quiesced:
            raise RuntimeError('malformed RLAST quarantined; platform recovery required')
        if self.controller.phase == p.Phase.QUIESCE:
            session.abort()
        session.tick(pins)
        self.dma_cycles += 1
        if not session.complete:
            return False
        if not session.quiesced:
            # Expected beat count does not establish that a malformed target is
            # drained. Keep command ownership; never acknowledge a clean reset.
            raise RuntimeError('malformed RLAST quarantined; platform recovery required')
        protocol_trace_check(session.trace)
        resetting = self.controller.phase == p.Phase.QUIESCE
        if session.succeeded and not resetting:
            if action.kind=='READ_A':
                self.a_spm = bytes(session.stage_data)
            elif action.kind=='READ_B':
                self.b_spm = bytes(session.stage_data)
            else:
                self.c_spm = None
        self.controller.cycle(completion=Completion(action.kind,session.succeeded))
        self.executed.append((action_identity(action),'ABORT' if resetting else 'OK' if session.succeeded else 'FAIL'))
        self._active_dma = self._dma_action = None
        if resetting or not session.succeeded:
            self.wave = None
            self.acc = self.a_spm = self.b_spm = self.c_spm = None
        return True

    def step(self,*,fail=False,reset=False):
        if type(fail) is not bool or type(reset) is not bool:
            raise ValueError('fault/reset switches must be bool')
        action,_ = self._command()
        if action.kind not in ('READ_A','READ_B','WRITE_C'):
            if self._active_dma is not None:
                raise ValueError('controller advanced before DMA completion')
            return super().step(fail=fail,reset=reset)
        if self._active_dma is None:
            self.begin_dma(inject_failure=fail)
        elif fail:
            raise ValueError('inject failure before DMA acceptance')
        if reset:
            self.controller.write(p.REG_CONTROL,p.CTRL_SOFT_RESET)
        while self._active_dma is not None:
            session = self._active_dma
            if session.cycles >= 100000:
                raise TimeoutError('DMA stalled; no forced reset or completion')
            self.tick_dma(self.dma_policy(session,session.cycles) if self.dma_policy else Signals())
        return action

    def run(self):
        while self.controller.current_action is not None:
            self.step()
        if self.controller.phase != p.Phase.DONE:
            raise ValueError('job did not complete successfully')
        if len(self.executed)!=len(self.expected_plan) or [x[0] for x in self.executed]!=[action_identity(a) for a in self.expected_plan]:
            raise ValueError('missing or reordered stages')
        if self.memory.image('C') != self.golden:
            raise ValueError('AXI-written C differs from independent P1-03 golden')
        if (self.memory.image('A'),self.memory.image('B')) != self.sources:
            raise ValueError('AXI changed A/B')
        if len(self.memory.write_log)!=self.s['output_tiles']*32 or len(self.memory.read_log)!=self.s['output_tiles']*self.s['k_chunks']*128:
            raise ValueError('incorrect accepted memory beat count')
        return self.memory.image('C')
