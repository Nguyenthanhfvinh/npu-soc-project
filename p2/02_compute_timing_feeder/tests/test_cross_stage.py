"""Include the three standalone P1 crosschecks in the discovery suite."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_against_p102_p103 import Crosscheck
