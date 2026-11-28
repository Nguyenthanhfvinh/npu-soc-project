# P2-05 — Current MAS/verification handoff

Current native WSL record: [regression.json](reports/regression.json). It includes
UTC start/finish, mode/test IDs/zero skips, source fingerprints and log hashes.
Six suites execute200 tests/mode: P1-05=15, P2-01=28, P2-02=38, P2-03=63,
P2-04=51 (42+9 INT), P2-04/P1-03 crosscheck=5. They overlap in scope.

Active manifests are9/9: P1-01…05/P2-01…04. Fingerprints include active P0,
P1-02 test logs and all package source/spec/log metadata. Missing manifests,
skip, source/log mismatch or generator mismatch fail the verifier.

MAS retains raw INT32/core ABI1.0. P0 model/config is now aligned. The22-row
matrix retains14 P0 IDs and8 P2 obligations; P2 test-selector statuses are not
full-system acceptance. Supplemental SystemC/trained/RTL/HAL evidence is linked
in traceability.json and the root project audit. PLAT-01…08 now select a pinned
Cheshire/CVA6 contract in [the decision register](INTEGRATION_DECISIONS.md).

Original Windows blocked records and older text reports are byte-preserved in
reports/technical_cleanup_20261018/before/ at project root. Mutable records now
describe WSL execution; they do not claim Windows policy changed.

Full Cheshire build/boot, real cache/PLIC execution, physical isolation/reset
proof, primitive SRAM and FPGA timing/resources remain separate OPEN gates.
No full P2/SoC sign-off is inferred from Python/SystemC or local RTL synthesis.
