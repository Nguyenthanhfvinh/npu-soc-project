# NPU SoC P2-02 R0 — Compute Timing / Feeder / SRAM

Proposed MAS package to merge at `p2/02_compute_timing_feeder/`, after the user-installed `p2/01_register_abi_interfaces/`.

Contents: MAS Markdown, Mermaid, cycle-stepped Python compute model, local tests, sibling-reference crosschecks, ABI integration checklist, reproducible logs, SHA256 manifest.

**Scope limitations:** the model verifies numerical wave propagation and ideal internal cycle events, not actual AXI/Regbus/IRQ timing, physical SRAM timing, RTL implementation, or FPGA/ASIC results. P2-01 JSON ABI is not included; **do not overwrite P2-01**.

To run after merge: `cd p2/02_compute_timing_feeder; python -m unittest discover -s tests -v`. Run `python -O` variant too; crosscheck requires existing P1 sibling references.
