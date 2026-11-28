# P2-02 ↔ P2-01 ABI Integration Checklist

The user has implemented ABI 1.0 (25 CSRs, JSON schema, auto-generated C header, Regbus model) in `p2/01_register_abi_interfaces/`. Those artifacts were not provided to this runtime, so the following items remain **unverified**, not presumed compatible.

- [ ] Map P2-01 job-launch output to internal `tile_start` and `chunk_start`; ensure valid dimensions/address snapshots from accepted START.
- [ ] Confirm valid M/N/K register limits and the action-count rejection policy are preserved.
- [ ] Confirm `soft_reset` clears or quiesces PE + feeder without overriding outstanding AXI drain protocol.
- [ ] Tie P2-02 `compute_done` to controller staging only, not job DONE/IRQ; job DONE waits final AXI write response.
- [ ] Map register-defined error codes to any compute stall/timeout error; do not invent CSR offsets in P2-02.
- [ ] Add assertion: no `chunk_start` before both A and B LOAD completion.
- [ ] Add assertion: no accumulator clear between K chunks of one output tile.
- [ ] Add assertion: no `collect_start` before last K chunk has drained.
- [ ] Add assertion: no compute stage can run while CSR/driver reset has revoked command ownership.
- [ ] Run P2-01 28/28 ABI regression **again** after attaching P2-02 and archive logs.

Once the actual P2-01 JSON schema is available, make the conversion explicit (adapter signals or generated SV types) and test on at least `1×10×1352` and `676×8×9` plus invalid/reset requests.
