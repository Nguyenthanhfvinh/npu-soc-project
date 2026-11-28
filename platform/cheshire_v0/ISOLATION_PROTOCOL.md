# NPU isolation/recovery sideband v1

Separate 256 B window at 0x03011000. ABI 1.0's 25 NPU registers are unchanged.
CONTROL +0: W1P REQUEST=1, RECOVER=2, RELEASE=4, one command per write.
STATUS +4: REQUEST=bit0, hardware ISOLATED_ACK=bit1, RECOVER_ACK=bit2.
REQUEST_ID +8: monotonically increasing uint32 epoch, READ_PENDING +12 and
WRITE_PENDING +16 are hardware counters/read-only observations.

FAULT_HOLD asserts isolate_req. Supervisor/fabric returns fabric_isolated only
after egress is blocked; ACK also requires either all observed requests drained,
or domain_reset_done AND old_responses_blocked. Missing/early LAST and unmatched
responses latch protocol fault, so a count merely reaching zero cannot prove
drain. Qualification must hold for two consecutive fabric clock samples.
Firmware cannot write ACK or domain_reset_done. Timeout, W1C and SOFT_RESET do
not manufacture those conditions. A permanently stalled domain can hold forever.

RECOVER requires qualified ACK and the current request epoch. It is forwarded to
NPU; NPU drops its retained old ownership/reset state only while isolated, then
returns recovery_ack. RELEASE is legal only after recovery_ack, and deasserts
isolate_req. New jobs stay blocked until isolation releases. Late old responses
remain suppressed until the whole recovery handshake finishes.

R0 Python/VP/RTL tests drive explicit fabric-side pins and prove local ordering;
they do not prove a real DDR/SoC supervisor has implemented the pins correctly.
The pinned PULP axi_isolate uses isolate_i/isolated_o for graceful drain; it cannot
by itself guarantee recovery from a target that never sends LAST. Reset-assisted
recovery therefore requires the explicitly separate response-domain reset and
egress suppression authority defined here. No arbitrary boolean proof API is an
operational recovery mechanism.

The active P4 platform wrapper now generates these conditions in RTL. An
independent AW/W full-burst boundary drains every exposed read/write frame.
A companion commit fence at DDR ingress retains ownership until actual memory
write acceptance, even when an adversarial target issues B early. ACK requires
both boundaries empty and repeated clean samples; software cannot bypass it.
The receiver epoch is reset only after all known frames terminate. Missing
RLAST with no later terminator remains held indefinitely. This is a drain-based
recovery implementation, not a board reset of a permanently broken DDR target.

The platform wrapper's traffic epoch advances on qualified ACK, so a queued
physical commit cannot be reclassified into the new epoch. REQUEST_ID is the
supervisor request counter; it increments earlier, on REQUEST, and is a
separate register. Late R/B responses are dropped during isolation/recovery;
the fixed ID=0 bus still requires the fabric not to replay retired responses
inside a new legitimate frame. The endpoint commit-ready signal must mean
memory visibility, not enqueue acceptance or AXI B issuance.

The connected Cheshire boot model adds target reset at `+0x14`: write 1 while
REQUEST is active; read RESET_ACTIVE bit 0 and RESET_DONE bit 1. The new
`npu_hal_reset_target` requests this operation and retains buffer ownership.
It is a SoC target-domain extension, unavailable on the earlier standalone
host-HAL fixture. NPU CSR ABI 1.0 remains 25 registers.

The shared DDR model has four burst slots and three beat stages after the
fabric. Entries retain their admission generation through actual array
retirement. Reset cancels old entries, returns terminal errors to retire old
fabric routing state, resets the target response generation and rejects tagged
internal replays. The NPU gasket must also be empty before ACK; this accounts
for W-before-AW traffic that has no ID until AW is received.

A 4,096-cycle hardware watchdog may request FAULT_HOLD/isolation when CPU fetch
is blocked by the hung target. It cannot set ACK. The independent reset and
retirement state must satisfy the hardware qualification before HAL recovery.
This closes the modeled target reset path, not a physical DDR controller or
malicious replay injected after the trusted generation boundary. See the
[actual CPU boot suite](../../p4/soc_boot/README.md).
