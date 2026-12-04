# P2-05 — Whole-NPU MAS & Verification Handoff (V0, R0)

P2-05 consolidates the P2-01…04 contracts and plans verification of the whole NPU. This is a **MAS/verification candidate handoff**, not an approval of the P2 hardware. The P2-04 live Python gate is an input; the RTL, SystemC/TLM VP, SoC/software and FPGA gates remain open.

| Document | Content |
|---|---|
| [Whole-NPU MAS](P2_05_NPU_SOC_MAS_V0.md) | V0 scope, modules/interfaces, ownership, memory, reset, software and cycle accounting |
| [Verification plan](VERIFICATION_PLAN.md) | Gates, scoreboards, planned assertions, coverage, pass/fail criteria and the P3…P7 roadmap |
| [Traceability matrix](REQUIREMENTS_TRACEABILITY.md) | All 14 P0 IDs and the P2 integration obligations; Python evidence and missing gates |
| [Matrix source](traceability.json) | Original IDs, actual test selectors and the verification plan; does not grant a system PASS from Python |
| [Integration decisions](INTEGRATION_DECISIONS.md) | P2-D01…D08, internal decisions and points that need platform information |
| [Handoff report](P2_05_HANDOFF_REPORT.md) | What was built and the limits of the conclusions |
| [Mermaid](diagrams/P2_05_NPU_SOC.mmd) | Logical module diagram; matches the block in the MAS |
| [Verifier](verify_handoff.py) | Checks traceability, links and source manifests, runs the real regression and records fingerprints/logs |

From the project root (Python 3.10+, standard library; GCC on PATH to run the C11 test):

```powershell
python p2/05_soc_integration_verification/verify_handoff.py --run
python p2/05_soc_integration_verification/verify_handoff.py --check
python -O p2/05_soc_integration_verification/verify_handoff.py --check
```

`--run` runs each suite separately in normal Python and `-O`: P1-05 **15**, P2-01 **28**, P2-02 **38**, P2-03 **63**, P2-04 discovery **51**, P2-04/P1-03 crosscheck **5**. The nine INT tests are already included in the 51; they are not counted again. This is 200 test runs per mode across six suites, whose scopes may overlap; it is not 200 independent requirements or new P2-05 tests.

The new results are in [reports/regression.json](reports/regression.json) and the per-suite logs. The verifier fails on any skip, wrong test count, command error, nonexistent test selector, missing P0 ID, changed source/log or wrong manifest. `--check` checks the integrity of the saved evidence and **does not rerun the regression**. If the matrix is changed, use `--render` and then `--run`; `--render` only generates Markdown from JSON and does not confirm results.

Active P0 is now V0-aligned. All nine P1/P2 package manifests and structured P1 reruns are checked. Current mutable evidence is native WSL; original package bytes remain in the root cleanup snapshot. P3 SystemC/trained and P4 RTL are supplemental execution records, distinct from these six P2 Python suites. Physical SoC sign-off stays open.
