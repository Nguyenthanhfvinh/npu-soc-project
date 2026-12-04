# P1-01 — SoC Architecture & Interface

**Status:** A proposed HAS R0 exists; not yet verified by a Cheshire build, simulation or FPGA.

- [HAS Markdown](P1_01_SYSTEM_ARCHITECTURE_V0.md): SoC diagram, subsystem ownership, Cheshire interfaces, DMA flow, assumptions and verification gates.
- [Mermaid block diagram](diagrams/P1_01_SOC_BLOCK_DIAGRAM.mmd): the diagram extracted from the code block in the HAS, editable with Mermaid-capable tools.
- [V0 baseline](../../p0/requirements/NPU_SoC_P0_V0_BASELINE.md): input requirements.

The diagram in the HAS and the `.mmd` file are currently identical. When changing the architecture, update both to avoid divergence.

The HAS was copied from `D:/Study/doan2/P1_01_SYSTEM_ARCHITECTURE_V0.md`; the path to the baseline was updated to match the project structure. The external original is kept unchanged.

Next: [P1-02 — PE / array / dataflow](../02_pe_array_dataflow/README.md). Before finalizing P1, the baseline status must be agreed, the Cheshire revision pinned, timeout/recovery added and the Python reference synchronized with V0.


## Technical cleanup — 2026-10-18

An active SHA256SUMS.txt now covers this package. All nine P1-01…05/P2-01…04 active package manifests are required by the P2-05 verifier. This adds integrity evidence, not implementation proof.
