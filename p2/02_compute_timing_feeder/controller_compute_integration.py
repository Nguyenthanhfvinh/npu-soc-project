"""P2-01 live stage controller -> P2-02 SRAM/PE/collector -> P1-03 DDR.

DMA stages retain P1-04's addressed transaction bridge (no AXI cycle timing).
COMPUTE advances the new wave engine and reports completion only after drain.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / '01_register_abi_interfaces'))
from csr_reference import CSRController, Completion, p104 as p
from stage_interface import describe
from controller_ddr_integration import ControllerDDRRunner, action_identity
from compute_timing_reference import TileWave, _validate, validate_stall_map


class TimingDDRRunner(ControllerDDRRunner):
    def __init__(self, a, b, *, controller, bases=(0x100000, 0x400000, 0x700000), stall_by_chunk=None):
        if not isinstance(controller, CSRController):
            raise ValueError('installed P2-01 CSRController required')
        if controller.phase != p.Phase.IDLE:
            raise ValueError('controller must be IDLE before programming')
        m, n, k = _validate(a, b)
        self.stalls = validate_stall_map(stall_by_chunk, m, n, k)
        super().__init__(a, b, controller=controller, bases=bases)
        # A software-visible 32-bit job token may repeat after reset/wrap.
        # Bind this behavioral runner to the actual accepted snapshot object.
        self._job_snapshot = controller._accepted_job
        self.wave = None
        self._active_compute = None
        self.internal_cycles = 0
        self.chunk_info = []
        self.commands = []

    def _command(self):
        if self.controller._accepted_job is not self._job_snapshot:
            raise ValueError('accepted job ownership changed')
        action = self.controller.current_action
        index = self.controller.action_index
        if action is None or index >= len(self.expected_plan):
            raise ValueError('no expected stage in flight')
        if action_identity(action) != action_identity(self.expected_plan[index]):
            raise ValueError('controller DMA action mismatch before execution')
        return action, describe(action, self.cfg, self.controller.job_count)

    def begin_compute(self):
        action, command = self._command()
        if self.controller.phase not in (p.Phase.COMPUTE, p.Phase.QUIESCE) or action.kind != 'COMPUTE' or self._active_compute is not None:
            raise ValueError('no new COMPUTE command')
        if self.wave is None or self.a_spm is None or self.b_spm is None:
            raise ValueError('COMPUTE requires both completed operand loads and tile clear')
        self.wave.begin_chunk(self.a_spm, self.b_spm, command.k_valid)
        self._active_compute = action
        self.commands.append(command)

    def tick_compute(self, ce=True):
        if self._active_compute is None:
            raise ValueError('no accepted COMPUTE')
        action, _ = self._command()
        if action != self._active_compute or self.controller.phase not in (p.Phase.COMPUTE, p.Phase.QUIESCE):
            raise ValueError('compute ownership changed')
        edge = self.wave.step(ce)
        self.internal_cycles += 1
        if self.wave.phase == 'CHUNK_DONE':
            self.chunk_info.append(self.wave.chunk_info[-1])
            self.acc = self.wave.acc
            self.a_spm = self.b_spm = None
            self.controller.cycle(completion=Completion('COMPUTE'))
            self.executed.append((action_identity(action), 'OK'))
            self._active_compute = None
            if self.controller.phase == p.Phase.IDLE:  # soft reset drained this stage
                self.wave = None
                self.acc = self.c_spm = None
        return edge

    def step(self, *, fail=False, reset=False):
        if type(fail) is not bool or type(reset) is not bool:
            raise ValueError('fault/reset switches must be bool')
        action, command = self._command()
        if fail:
            if self._active_compute is not None:
                raise ValueError('inject stage failure before starting COMPUTE')
            super().step(fail=True, reset=reset)
            self.wave = None
            self.acc = self.a_spm = self.b_spm = self.c_spm = None
            return action
        if action.kind == 'COMPUTE':
            if self._active_compute is None:
                self.begin_compute()
            if reset:
                self.controller.write(p.REG_CONTROL, p.CTRL_SOFT_RESET)
            while self._active_compute is not None:
                if self.wave.phase == 'WAVE':
                    for _ in range(self.stalls.get((action.tile, action.chunk), {}).get(self.wave.wave_tick, 0)):
                        self.tick_compute(False)
                self.tick_compute()
            return action
        if self._active_compute is not None:
            raise ValueError('stage advanced before compute drain')
        if action.kind == 'COLLECT':
            if self.wave is None or self.wave.phase != 'CHUNK_DONE' or self.wave.total_k != self.k:
                raise ValueError('COLLECT before final K chunk drain')
            if reset:
                self.controller.write(p.REG_CONTROL, p.CTRL_SOFT_RESET)
            self.c_spm = self.wave.collect_packed()
            self.internal_cycles += 32
            self.commands.append(command)
            self.controller.cycle(completion=Completion('COLLECT'))
            self.executed.append((action_identity(action), 'OK'))
            if self.controller.phase == p.Phase.IDLE:
                self.wave = None
                self.acc = self.c_spm = None
            return action
        super().step(reset=reset)
        self.commands.append(command)
        if self.controller.phase == p.Phase.IDLE:
            self.wave = None
            self.acc = self.a_spm = self.b_spm = self.c_spm = None
        elif command.clear_acc:
            self.wave = TileWave(command.m_valid, command.n_valid)
            self.internal_cycles += 1
        return action
