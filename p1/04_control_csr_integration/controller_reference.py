"""NPU V0 P1-04 behavioral CSR/FSM/IRQ reference, *not* clock or AXI accurate.

Pure Python 3 standard library. Connect with P1-03 transaction model in MAS/VP;
model triggers completion events explicitly for every planned stage.
"""
from dataclasses import dataclass
from enum import Enum, IntEnum
import unittest

NPU_ID = 0x4E505530  # ASCII 'NPU0'
REG_ID = 0x000
REG_CONTROL = 0x004
REG_STATUS = 0x008
REG_IRQ_ENABLE = 0x00C
REG_IRQ_STATUS = 0x010
REG_ERROR_CODE = 0x014
REG_REJECT_STATUS = 0x018
REG_A_LO, REG_A_HI = 0x020, 0x024
REG_B_LO, REG_B_HI = 0x028, 0x02C
REG_C_LO, REG_C_HI = 0x030, 0x034
REG_M, REG_N, REG_K = 0x038, 0x03C, 0x040
REG_ACTION_INDEX = 0x044
REG_ACTION_COUNT = 0x048
REG_JOB_COUNT = 0x04C

CTRL_START, CTRL_SOFT_RESET = 1, 2
IRQ_DONE, IRQ_ERROR = 1, 2
STATUS_BUSY, STATUS_DONE, STATUS_ERROR, STATUS_QUIESCE, STATUS_IDLE = 1, 2, 4, 8, 16
REJECT_BUSY_START = 1
MAX_M, MAX_N, MAX_K = 1024, 256, 4096  # V0 R1 command limits, P2 TBD
MAX_ACTIONS = 65536  # Behavioral-model command-plan safety budget; P2 must define hardware counter width
MAX_U64_EXCL = 1 << 64


class ErrorCode(IntEnum):
    NONE = 0
    BAD_DIM = 1
    BAD_ALIGN = 2
    ADDRESS_OVERFLOW = 3
    ADDRESS_OVERLAP = 4
    DMA_READ_ERROR = 5
    DMA_WRITE_ERROR = 6
    COMPUTE_ERROR = 7
    COLLECT_ERROR = 8


class Phase(str, Enum):
    IDLE = 'IDLE'
    READ_A = 'READ_A'
    READ_B = 'READ_B'
    COMPUTE = 'COMPUTE'
    COLLECT = 'COLLECT'
    WRITE_C = 'WRITE_C'
    DONE = 'DONE'
    ERROR = 'ERROR'
    QUIESCE = 'QUIESCE'


@dataclass(frozen=True)
class Action:
    kind: str
    tile: int
    chunk: int
    addr: int
    size: int


@dataclass(frozen=True)
class JobConfig:
    m: int
    n: int
    k: int
    a_base: int
    b_base: int
    c_base: int


def _is_int(v):
    return type(v) is int


def _shape(cfg):
    if not all(_is_int(x) for x in (cfg.m,cfg.n,cfg.k)) or not (1 <= cfg.m <= MAX_M and 1 <= cfg.n <= MAX_N and 1 <= cfg.k <= MAX_K):
        return None, ErrorCode.BAD_DIM
    mtiles = (cfg.m+7)//8
    ntiles = (cfg.n+7)//8
    kchunks = (cfg.k+63)//64
    t = mtiles * ntiles
    if t * (3*kchunks + 2) > MAX_ACTIONS:
        return None, ErrorCode.BAD_DIM
    return (t, kchunks, t*kchunks*512, t*kchunks*512, t*256), ErrorCode.NONE


def validate_job(cfg):
    """Return ErrorCode. No throwing for a user-provided invalid hardware request."""
    if not isinstance(cfg, JobConfig):
        raise ValueError('expected JobConfig')
    sz, err = _shape(cfg)
    if err:
        return err
    _, _, a_len, b_len, c_len = sz
    spans=[]
    for base, length in ((cfg.a_base,a_len),(cfg.b_base,b_len),(cfg.c_base,c_len)):
        if not _is_int(base) or base<0 or base>=MAX_U64_EXCL:
            return ErrorCode.ADDRESS_OVERFLOW
        if base%8:
            return ErrorCode.BAD_ALIGN
        if base+length > MAX_U64_EXCL:
            return ErrorCode.ADDRESS_OVERFLOW
        spans.append((base, base+length))
    for i in range(3):
        for j in range(i+1,3):
            if max(spans[i][0],spans[j][0]) < min(spans[i][1],spans[j][1]):
                return ErrorCode.ADDRESS_OVERLAP
    return ErrorCode.NONE


def job_actions(cfg):
    err = validate_job(cfg)
    if err:
        raise ValueError(f'invalid job: {err.name}')
    sz,_ = _shape(cfg)
    tiles,chunks,*_ = sz
    seq=[]
    for tile in range(tiles):
        for ch in range(chunks):
            offset=(tile*chunks+ch)*512
            seq.extend((Action('READ_A',tile,ch,cfg.a_base+offset,512),
                        Action('READ_B',tile,ch,cfg.b_base+offset,512),
                        Action('COMPUTE',tile,ch,-1,0)))
        seq.extend((Action('COLLECT',tile,-1,-1,256),
                    Action('WRITE_C',tile,-1,cfg.c_base+tile*256,256)))
    return tuple(seq)


class NPUController:
    _CONFIG_REGS = frozenset((REG_A_LO,REG_A_HI,REG_B_LO,REG_B_HI,REG_C_LO,REG_C_HI,REG_M,REG_N,REG_K))
    _REGS = frozenset((REG_ID,REG_CONTROL,REG_STATUS,REG_IRQ_ENABLE,REG_IRQ_STATUS,REG_ERROR_CODE,
                      REG_REJECT_STATUS,REG_A_LO,REG_A_HI,REG_B_LO,REG_B_HI,REG_C_LO,REG_C_HI,
                      REG_M,REG_N,REG_K,REG_ACTION_INDEX,REG_ACTION_COUNT,REG_JOB_COUNT))

    def __init__(self):
        self.hard_reset()

    def hard_reset(self):
        """Only use for clean startup in the reference. Real AXI reset with traffic pending remains unverified."""
        self.regs = {addr:0 for addr in self._CONFIG_REGS}
        self.phase = Phase.IDLE
        self.irq_enable = 0
        self.irq_status = 0
        self.error_code = ErrorCode.NONE
        self.reject_status = 0
        self.actions = ()
        self.action_index = 0
        self.job_count = 0
        self._soft_reset_waiting = False
        self._accepted_job = None

    @property
    def current_action(self):
        if self.phase in (Phase.IDLE,Phase.DONE,Phase.ERROR):
            return None
        if self.action_index >= len(self.actions):
            return None
        return self.actions[self.action_index]

    @property
    def irq(self):
        return bool(self.irq_enable & self.irq_status)

    def _status(self):
        if self.phase == Phase.IDLE: return STATUS_IDLE
        if self.phase == Phase.DONE: return STATUS_DONE
        if self.phase == Phase.ERROR: return STATUS_ERROR
        if self.phase == Phase.QUIESCE: return STATUS_BUSY|STATUS_QUIESCE
        return STATUS_BUSY

    def read(self, offset):
        self._check_addr(offset)
        if offset == REG_ID: return NPU_ID
        if offset == REG_CONTROL: return 0  # command pulses, no persistent START
        if offset == REG_STATUS: return self._status()
        if offset == REG_IRQ_ENABLE: return self.irq_enable
        if offset == REG_IRQ_STATUS: return self.irq_status
        if offset == REG_ERROR_CODE: return int(self.error_code)
        if offset == REG_REJECT_STATUS: return self.reject_status
        if offset == REG_ACTION_INDEX: return self.action_index
        if offset == REG_ACTION_COUNT: return len(self.actions)
        if offset == REG_JOB_COUNT: return self.job_count
        return self.regs[offset]

    def _check_addr(self, offset):
        if not _is_int(offset) or offset not in self._REGS:
            raise ValueError('unmapped or misaligned 32-bit register offset')

    def write(self, offset, value):
        self._check_addr(offset)
        if not _is_int(value) or not (0 <= value <= 0xFFFFFFFF):
            raise ValueError('register write data must be uint32 (not bool)')
        if offset in self._CONFIG_REGS:
            if self.phase != Phase.IDLE:
                raise ValueError('configuration registers are writable only in IDLE')
            self.regs[offset]=value
            return
        if offset == REG_CONTROL:
            if value & ~(CTRL_START|CTRL_SOFT_RESET) or value == (CTRL_START|CTRL_SOFT_RESET):
                raise ValueError('invalid CONTROL write')
            if value == CTRL_START: self._start()
            elif value == CTRL_SOFT_RESET: self._soft_reset()
            return
        if offset == REG_IRQ_ENABLE:
            if value & ~(IRQ_DONE|IRQ_ERROR):
                raise ValueError('reserved IRQ_ENABLE bits')
            self.irq_enable=value
            return
        if offset == REG_IRQ_STATUS:
            if value & ~(IRQ_DONE|IRQ_ERROR):
                raise ValueError('reserved IRQ_STATUS bits')
            # W1C only for sticky completion/error event latches.
            self.irq_status &= ~value
            if self.phase == Phase.DONE and not (self.irq_status & IRQ_DONE):
                self.phase = Phase.IDLE
                self._clear_current_job()
            elif self.phase == Phase.ERROR and not (self.irq_status & IRQ_ERROR):
                self.phase = Phase.IDLE
                self.error_code = ErrorCode.NONE
                self._clear_current_job()
            return
        if offset == REG_REJECT_STATUS:
            if value & ~REJECT_BUSY_START:
                raise ValueError('reserved REJECT_STATUS bits')
            self.reject_status &= ~value
            return
        raise ValueError('read-only register')

    def _config(self):
        a = (self.regs[REG_A_HI]<<32) | self.regs[REG_A_LO]
        b = (self.regs[REG_B_HI]<<32) | self.regs[REG_B_LO]
        c = (self.regs[REG_C_HI]<<32) | self.regs[REG_C_LO]
        return JobConfig(self.regs[REG_M],self.regs[REG_N],self.regs[REG_K],a,b,c)

    def _clear_current_job(self):
        self.actions=()
        self.action_index=0
        self._accepted_job=None

    def _raise_error(self, code):
        self.error_code=ErrorCode(code)
        self.phase=Phase.ERROR
        self.irq_status |= IRQ_ERROR

    def _start(self):
        if self.phase != Phase.IDLE:
            self.reject_status |= REJECT_BUSY_START
            return
        cfg=self._config()
        err=validate_job(cfg)
        if err:
            self._raise_error(err)
            return
        self._accepted_job=cfg
        self.actions=job_actions(cfg)
        self.action_index=0
        self.phase=Phase(self.actions[0].kind)
        self.job_count+=1

    def _soft_reset(self):
        if self.phase in (Phase.IDLE,Phase.DONE,Phase.ERROR):
            self.hard_reset()
        else:
            # Stop issuing new work. Await previously issued active operation.
            self.phase=Phase.QUIESCE
            self._soft_reset_waiting=True

    def complete(self, kind, *, ok=True):
        """Explicit *whole-stage* completion: read response complete, compute finished,
        collector complete, or AXI write *BRESP* received. No real handshakes modeled.
        """
        active=self.current_action
        if active is None:
            raise ValueError('no operation outstanding')
        if kind != active.kind or type(ok) is not bool:
            raise ValueError('wrong event kind or completion value')
        if self.phase == Phase.QUIESCE:
            # All stages serialized: active stage finished, no other requests issued.
            self.hard_reset()
            return
        if not ok:
            if kind in ('READ_A','READ_B'): code=ErrorCode.DMA_READ_ERROR
            elif kind=='WRITE_C': code=ErrorCode.DMA_WRITE_ERROR
            elif kind=='COLLECT': code=ErrorCode.COLLECT_ERROR
            else: code=ErrorCode.COMPUTE_ERROR
            self._raise_error(code)
            return
        self.action_index+=1
        if self.action_index == len(self.actions):
            self.phase=Phase.DONE
            self.irq_status |= IRQ_DONE
        else:
            self.phase=Phase(self.actions[self.action_index].kind)

    def run_until_done(self):
        while self.current_action is not None:
            self.complete(self.current_action.kind)
        return self.phase


def program(ctrl, cfg):
    """Software demonstration: program 64-bit addresses by LO/HI, then dimensions."""
    for low, high, base in ((REG_A_LO,REG_A_HI,cfg.a_base),
                            (REG_B_LO,REG_B_HI,cfg.b_base),
                            (REG_C_LO,REG_C_HI,cfg.c_base)):
        if not _is_int(base) or base<0 or base>=MAX_U64_EXCL:
            raise ValueError('software address must be unsigned 64-bit')
        ctrl.write(low, base & 0xFFFFFFFF)
        ctrl.write(high, base >> 32)
    for offset,val in ((REG_M,cfg.m),(REG_N,cfg.n),(REG_K,cfg.k)):
        ctrl.write(offset,val)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.x=NPUController()
        self.cfg=JobConfig(1,10,1352,0x100000,0x400000,0x700000)

    def start(self,cfg=None):
        program(self.x,cfg or self.cfg)
        self.x.write(REG_CONTROL,CTRL_START)

    def test_hard_reset_id_and_defaults(self):
        self.assertEqual(self.x.read(REG_ID),NPU_ID)
        self.assertEqual(self.x.read(REG_STATUS),STATUS_IDLE)
        self.assertEqual(self.x.read(REG_CONTROL),0)
        self.assertEqual(self.x.read(REG_IRQ_STATUS),0)
        self.assertFalse(self.x.irq)

    def test_job_plan_shape_matches_p103(self):
        self.start()
        self.assertEqual(len(self.x.actions),2*(22*3+2))
        self.assertEqual(self.x.actions[0],Action('READ_A',0,0,0x100000,512))
        self.assertEqual(self.x.actions[-1],Action('WRITE_C',1,-1,0x700100,256))
        self.assertEqual(self.x.read(REG_ACTION_COUNT),136)

    def test_success_requires_last_bresp(self):
        self.start()
        for a in self.x.actions[:-1]:
            self.x.complete(a.kind)
        self.assertEqual(self.x.phase,Phase.WRITE_C)
        self.assertEqual(self.x.read(REG_STATUS),STATUS_BUSY)
        self.assertEqual(self.x.read(REG_IRQ_STATUS),0)
        self.x.complete('WRITE_C')
        self.assertEqual(self.x.phase,Phase.DONE)
        self.assertEqual(self.x.read(REG_IRQ_STATUS),IRQ_DONE)

    def test_irq_mask_and_w1c(self):
        self.start()
        self.x.run_until_done()
        self.assertFalse(self.x.irq)
        self.x.write(REG_IRQ_ENABLE,IRQ_DONE)
        self.assertTrue(self.x.irq)
        self.x.write(REG_IRQ_STATUS,IRQ_ERROR)
        self.assertTrue(self.x.irq)
        self.x.write(REG_IRQ_STATUS,IRQ_DONE)
        self.assertEqual(self.x.phase,Phase.IDLE)
        self.assertFalse(self.x.irq)

    def test_no_second_start_while_busy(self):
        self.start()
        outstanding=self.x.current_action
        self.x.write(REG_CONTROL,CTRL_START)
        self.assertEqual(self.x.read(REG_REJECT_STATUS),REJECT_BUSY_START)
        self.assertEqual(self.x.current_action,outstanding)
        self.assertEqual(self.x.read(REG_STATUS),STATUS_BUSY)
        self.x.run_until_done()
        self.assertEqual(self.x.phase,Phase.DONE)
        self.x.write(REG_REJECT_STATUS,REJECT_BUSY_START)
        self.assertEqual(self.x.read(REG_REJECT_STATUS),0)

    def test_no_start_before_ack(self):
        self.start()
        self.x.run_until_done()
        prev=self.x.read(REG_JOB_COUNT)
        self.x.write(REG_CONTROL,CTRL_START)
        self.assertEqual(self.x.read(REG_JOB_COUNT),prev)
        self.assertEqual(self.x.phase,Phase.DONE)
        self.x.write(REG_IRQ_STATUS,IRQ_DONE)
        self.x.write(REG_CONTROL,CTRL_START)
        self.assertEqual(self.x.read(REG_JOB_COUNT),prev+1)

    def test_fault_bad_dimensions(self):
        self.start(JobConfig(1,1,4097,0x100000,0x400000,0x700000))
        self.assertEqual(self.x.phase,Phase.ERROR)
        self.assertEqual(self.x.error_code,ErrorCode.BAD_DIM)
        self.assertEqual(self.x.read(REG_IRQ_STATUS),IRQ_ERROR)
        self.assertEqual(self.x.read(REG_JOB_COUNT),0)

    def test_bad_align(self):
        self.start(JobConfig(1,1,1,0x100001,0x400000,0x700000))
        self.assertEqual(self.x.error_code,ErrorCode.BAD_ALIGN)

    def test_overlap(self):
        self.start(JobConfig(1,1,1,0x100000,0x100080,0x700000))
        self.assertEqual(self.x.error_code,ErrorCode.ADDRESS_OVERLAP)

    def test_address_overflow(self):
        self.start(JobConfig(1,1,1,(1<<64)-256,0x400000,0x700000))
        self.assertEqual(self.x.error_code,ErrorCode.ADDRESS_OVERFLOW)

    def test_axi_read_error(self):
        self.start()
        self.x.write(REG_IRQ_ENABLE,IRQ_ERROR)
        self.x.complete('READ_A',ok=False)
        self.assertEqual(self.x.phase,Phase.ERROR)
        self.assertEqual(self.x.error_code,ErrorCode.DMA_READ_ERROR)
        self.assertTrue(self.x.irq)
        with self.assertRaises(ValueError): self.x.complete('READ_A')
        self.x.write(REG_IRQ_STATUS,IRQ_ERROR)
        self.assertEqual(self.x.phase,Phase.IDLE)
        self.assertEqual(self.x.error_code,ErrorCode.NONE)

    def test_axi_write_error(self):
        self.start(JobConfig(1,1,1,0x100000,0x400000,0x700000))
        while self.x.current_action.kind!='WRITE_C':
            self.x.complete(self.x.current_action.kind)
        self.x.complete('WRITE_C',ok=False)
        self.assertEqual(self.x.phase,Phase.ERROR)
        self.assertEqual(self.x.error_code,ErrorCode.DMA_WRITE_ERROR)
        self.assertFalse(bool(self.x.read(REG_IRQ_STATUS)&IRQ_DONE))

    def test_collector_error(self):
        self.start(JobConfig(1,1,1,0x100000,0x400000,0x700000))
        while self.x.current_action.kind!='COLLECT':
            self.x.complete(self.x.current_action.kind)
        self.x.complete('COLLECT',ok=False)
        self.assertEqual(self.x.error_code,ErrorCode.COLLECT_ERROR)

    def test_out_of_order_event_rejected(self):
        self.start()
        with self.assertRaises(ValueError): self.x.complete('WRITE_C')
        self.assertEqual(self.x.phase,Phase.READ_A)
        self.assertEqual(self.x.read(REG_ACTION_INDEX),0)

    def test_illegal_mmio_and_readonly(self):
        for reg,v in ((REG_STATUS,1),(REG_ID,1),(REG_ERROR_CODE,0),(REG_IRQ_ENABLE,4),
                      (REG_CONTROL,3),(REG_CONTROL,4),(REG_A_LO,True),(3,1)):
            with self.assertRaises(ValueError): self.x.write(reg,v)
        with self.assertRaises(ValueError): self.x.read(3)
        with self.assertRaises(ValueError): self.x.read(0x1C)

    def test_write_config_while_busy_rejected(self):
        self.start()
        before=self.x.read(REG_M)
        with self.assertRaises(ValueError): self.x.write(REG_M,2)
        self.assertEqual(self.x.read(REG_M),before)

    def test_soft_reset_idle_clears_registers(self):
        program(self.x,self.cfg)
        self.x.write(REG_IRQ_ENABLE,3)
        self.x.write(REG_CONTROL,CTRL_SOFT_RESET)
        self.assertEqual(self.x.read(REG_M),0)
        self.assertEqual(self.x.read(REG_IRQ_ENABLE),0)
        self.assertEqual(self.x.phase,Phase.IDLE)

    def test_soft_reset_busy_waits_active_operation(self):
        self.start()
        self.x.write(REG_IRQ_ENABLE,IRQ_DONE|IRQ_ERROR)
        self.x.write(REG_CONTROL,CTRL_SOFT_RESET)
        self.assertEqual(self.x.phase,Phase.QUIESCE)
        self.assertEqual(self.x.read(REG_STATUS),STATUS_BUSY|STATUS_QUIESCE)
        self.assertFalse(self.x.irq)
        self.x.write(REG_CONTROL,CTRL_START)
        self.assertEqual(self.x.read(REG_REJECT_STATUS),1)
        self.x.complete('READ_A')
        self.assertEqual(self.x.phase,Phase.IDLE)
        self.assertEqual(self.x.read(REG_IRQ_STATUS),0)
        self.assertEqual(self.x.read(REG_JOB_COUNT),0)

    def test_soft_reset_during_write_waits_bresp(self):
        self.start(JobConfig(1,1,1,0x100000,0x400000,0x700000))
        while self.x.current_action.kind != 'WRITE_C':
            self.x.complete(self.x.current_action.kind)
        self.x.write(REG_CONTROL,CTRL_SOFT_RESET)
        self.assertEqual(self.x.phase,Phase.QUIESCE)
        self.x.complete('WRITE_C')
        self.assertEqual(self.x.phase,Phase.IDLE)
        self.assertFalse(self.x.irq)

    def test_error_ack_rearm(self):
        self.start(JobConfig(0,1,2,0x100000,0x400000,0x700000))
        self.assertEqual(self.x.phase,Phase.ERROR)
        self.x.write(REG_IRQ_STATUS,IRQ_ERROR)
        self.assertEqual(self.x.phase,Phase.IDLE)
        self.start(JobConfig(1,1,1,0x100000,0x400000,0x700000))
        self.assertEqual(self.x.phase,Phase.READ_A)

    def test_max_k(self):
        cfg=JobConfig(1,1,4096,0x100000,0x400000,0x700000)
        self.start(cfg)
        self.assertEqual(self.x.read(REG_ACTION_COUNT),64*3+2)

    def test_no_irq_on_busy_reject(self):
        self.start()
        self.x.write(REG_IRQ_ENABLE,IRQ_ERROR)
        self.x.write(REG_CONTROL,CTRL_START)
        self.assertFalse(self.x.irq)
        self.assertEqual(self.x.read(REG_REJECT_STATUS),1)

    def test_64_bit_address_config(self):
        cfg=JobConfig(1,1,1,(1<<32)+0x1000,(1<<32)+0x2000,(1<<32)+0x3000)
        self.start(cfg)
        self.assertEqual(self.x.current_action.addr,(1<<32)+0x1000)

    def test_invalid_value_types(self):
        for cfg in (JobConfig(True,1,1,0,4096,8192),
                    JobConfig(1,1,1,3.5,4096,8192),
                    JobConfig(1,1,1,0,4096,8192.5)):
            self.assertNotEqual(validate_job(cfg),ErrorCode.NONE)

    def test_mn_upper_limit(self):
        self.start(JobConfig(1025,1,1,0x100000,0x400000,0x700000))
        self.assertEqual(self.x.error_code,ErrorCode.BAD_DIM)

    def test_cnn_convolution_shape_676x8x9(self):
        cfg=JobConfig(676,8,9,0x100000,0x400000,0x700000)
        self.assertEqual(validate_job(cfg),ErrorCode.NONE)
        self.start(cfg)
        self.assertEqual(self.x.phase,Phase.READ_A)
        self.assertEqual(self.x.read(REG_ACTION_COUNT),85*5)
        self.assertEqual(self.x.actions[-1],Action('WRITE_C',84,-1,cfg.c_base+84*256,256))
        self.x.run_until_done()
        self.assertEqual(self.x.phase,Phase.DONE)

    def test_command_plan_safety_cap(self):
        cfg=JobConfig(1024,256,4096,0x100000,0x30000000,0x50000000)
        self.assertEqual(validate_job(cfg),ErrorCode.BAD_DIM)
        self.start(cfg)
        self.assertEqual(self.x.phase,Phase.ERROR)

    def test_1024x1x1_accepted(self):
        cfg=JobConfig(1024,1,1,0x100000,0x400000,0x700000)
        self.assertEqual(validate_job(cfg),ErrorCode.NONE)
        self.start(cfg)
        self.assertEqual(self.x.read(REG_ACTION_COUNT),128*5)



if __name__=='__main__':
    unittest.main(verbosity=2)
