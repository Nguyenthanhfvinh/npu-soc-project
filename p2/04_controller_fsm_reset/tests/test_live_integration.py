"""Also discover INT-01..INT-09 with the existing P2-04 regression command."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_controller_fsm_live import TestControllerFSMLive
