"""Only integration code imports installed models; the golden never imports this."""
import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'p2/04_controller_fsm_reset'))
from controller_fsm_live_integration import (ControllerFSMLiveIntegration, CSRController, Request,
    Controller, TileWave, DMASession, ImageMemory, Signals, State, OFFSETS, abi, reference)
from axi_dma_reference import protocol_trace_check
from stage_interface import describe

source = ROOT / 'p1/02_pe_array_dataflow/systolic_reference.py'
spec = importlib.util.spec_from_file_location('p301_installed_p102', source)
p102 = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = p102
spec.loader.exec_module(p102)


def source_paths():
    expected = {
        'controller_fsm_reference': 'p2/04_controller_fsm_reset/controller_fsm_reference.py',
        'csr_reference': 'p2/01_register_abi_interfaces/csr_reference.py',
        'compute_timing_reference': 'p2/02_compute_timing_feeder/compute_timing_reference.py',
        'axi_dma_reference': 'p2/03_axi_dma/axi_dma_reference.py',
        'controller_dma_integration': 'p2/03_axi_dma/controller_dma_integration.py',
        'scratchpad_dma_reference': 'p1/03_scratchpad_dma/scratchpad_dma_reference.py',
        'stage_interface': 'p2/01_register_abi_interfaces/stage_interface.py',
        'controller_fsm_live_integration': 'p2/04_controller_fsm_reset/controller_fsm_live_integration.py',
        'controller_reference': 'p1/04_control_csr_integration/controller_reference.py',
        'p301_installed_p102': 'p1/02_pe_array_dataflow/systolic_reference.py',
    }
    for name, relative in expected.items():
        if Path(sys.modules[name].__file__).resolve() != (ROOT / relative).resolve():
            raise ValueError(f'wrong installed source: {name}')
    return expected


source_paths()  # Missing/misdirected dependency is an error, never SKIP.
