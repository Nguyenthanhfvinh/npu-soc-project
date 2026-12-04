# Update project-root and p1 README status

The root and P1 README files in this project have been synchronized with P1-03 R1. Their original contents are preserved in `.p103-r1.bak` backups alongside each file. P1-04 is the next architecture step; P1-04/P1-05 remain unimplemented.

From the project root, run:

```bash
python p1/03_scratchpad_dma/sync_parent_readmes.py --project-root .
```

The script makes a `.p103-r1.bak` file for each parent README before changing it.
It updates the P1-03 table status cell before interpreting any next-step wording. The known overview sentence `P1-03 to P1-05 currently have only guidance READMEs` becomes `P1-04 to P1-05 currently have only guidance READMEs`. Explicit next-step lines move to P1-04; recognized Markdown links retain a destination pointing to the new phase. Unrelated text, fenced code blocks and line endings are preserved. A small status footer is added only if no current P1-03 status exists.

Running the script again leaves already-current content unchanged. Missing parent README files are reported. Test the synchronizer from its folder with `python test_sync_parent_readmes.py` (9 tests), or `python -O test_sync_parent_readmes.py`.

Target parent status text:

```text
P1-01 — System Architecture: draft
P1-02 — Compute Engine: R1, Python-verified
P1-03 — Scratchpad & DMA: R1, Python-verified (29/29 tests; AXI/RTL pending)
Next: P1-04 — CSR, Controller, Interrupt
```

**Do not** claim full verification or FPGA timing sign-off at P1-03.
