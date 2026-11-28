# NPU V0 golden vector format v1

Format tag: `npu-v0-golden-v1`. All files are deterministic, no timestamps/random host state in the bundle. JSON is UTF-8, two-space indentation, LF and trailing newline. Numeric values must be integer tokens; floating/exponent tokens (including1.0/1e999), nonfinite values and duplicate keys are rejected by the Python consumer. Wire flags remain JSON booleans. Binary streams have no headers, strides or host struct padding.

## Directory and integrity

```text
vectors/
  index.json                 # ordered case IDs and file lengths/SHA256
  request_cases.json         # 21 CSR START validation checkpoints
  SHA256SUMS.txt             # all bundle files except itself
  <case_id>/
    case.json                # shape/job/regions/input matrices/expected C
    a_rowmajor_i8.bin
    b_rowmajor_i8.bin
    c_rowmajor_i32.bin
    a_packed.bin
    b_packed.bin
    c_packed.bin
    actions.json             # expected action + exact ABI wire + burst geometry
```

`index.files` covers every case/payload/request file; it excludes index itself and SHA256SUMS to avoid self-reference. SHA256SUMS additionally covers index. Each case lists its seven payload/action files with byte counts and SHA256, matching the index. No compressed archive, pickle or executable content is needed to consume vectors. `generate_vectors.py --check` checks exact file set and rebuilt bytes, including index/manifest; `read_case` independently checks recorded case/payload hashes without calling the builder. A hash pass alone is not arithmetic verification.

Case IDs are lowercase `[a-z0-9_]+`. Filenames are fixed, not arbitrary paths from the bundle. Version mismatch, missing/truncated/modified files, unsafe IDs and symlinks are errors. The generator refuses unmanaged output files and never recursively deletes them. Consumers must verify integrity before submitting stimuli; parse using explicit widths, reject unexpected format and never execute JSON descriptions as instructions.

## Scalar fields and metadata

`case.json` fields: format, id, description, job, job_id, address_bits, dma_regions, padding_byte, seed, a, b, expected_c, sizes, files. Matrices are row-major integer arrays. `job` contains m/n/k as integers and a_base/b_base/c_base as **16-digit lowercase hex strings** (`0x0000000100100000`, etc.). `dma_regions` contains [start,end) hex pairs. An exclusive end2^64 is the exceptional17-digit string `0x10000000000000000`; it needs extended arithmetic, not a truncated uint64. Sizes/counts are small exact JSON integers. seed=null identifies hand stimuli; other seeds use the defined LCG32, with zero_output explicitly zeroing A.

LCG state is initialized from seed. For each value, update `(1664525*state+1013904223) mod2^32`, then output `(state>>24)-128`. Fill all A row-major, then all B row-major. Seed plus description is provenance; the explicit matrices/binaries are the authoritative stimuli. No dependency on Python's random version or NumPy.

INT8 bytes are two's-complement signed; decode b as b if b<128 else b-256. INT32 is two's-complement **little-endian**, range -2^31..2^31-1. A/B row-major lengths M*K and K*N; logical C length4*M*N. Do not interpret payload using native host endianness or unsigned MACs.

## Packed layout equations

Let `NT=ceil(N/8)`, `Q=ceil(K/64)`, `tile=floor(i/8)*NT+floor(j/8)`. Output tile order is M outer/N inner.

- A logical A[i,q] is replicated for every output N tile nj. Byte offset `((floor(i/8)*NT+nj)*Q+floor(q/64))*512+(q mod64)*8+(i mod8)`.
- B logical B[q,j] is replicated for every output M tile mi. Byte offset `((mi*NT+floor(j/8))*Q+floor(q/64))*512+(q mod64)*8+(j mod8)`.
- C[i,j] INT32 begins at `tile*256+((i mod8)*8+(j mod8))*4`.

A/B packed lengths each `ceil(M/8)*NT*Q*512`; C `ceil(M/8)*NT*256`. Each A/B chunk is64 64-bit words, one K slot with eight row/column lanes. C is32 64-bit words; each word contains consecutive row-major INT32 lanes2w and2w+1 in little-endian order.

Default padding_byte=0. The two dirty cases fill **invalid** A/B M/N/K slots with0xa5 or0xff; valid bytes are unchanged and metadata declares the byte. A consumer must use m_valid/n_valid/k_valid, not infer valid work from zero values. Every invalid C lane must be zero regardless of A/B padding.

## Expected actions and wires

Each actions.json array entry has index, kind, tile, chunk, addr, size, wire, bursts. `chunk=null` for COLLECT/WRITE_C; `addr=null` for COMPUTE/COLLECT. These are descriptive sentinels, never hardware wire values. Sequence is READ_A/B/COMPUTE per K chunk, then COLLECT/WRITE_C per tile. Action byte sizes512/512/0/256/256. Descriptive null maps to the earlier Python action -1 when cross-checking P1; actual wire unused fields are zero.

`wire` contains P2-01 fields: kind3b codes0..4, job_id/tile/chunk32b, addr64b hex, byte_count16b, m_valid/n_valid4b, k_valid7b, clear_acc/last_k booleans. READ_A chunk0 alone has clear_acc=true. last_k applies to reads/compute only. job_id=1 for a fresh job. There is no extra bus epoch or AXI ID field and no byte-packed SystemVerilog struct ABI implied by JSON member order.

`bursts` is empty for internal stages; otherwise each has addr hex, beats1..16, size3, len=beats-1, burst="INCR". Greedy full-width bursts stop before4KiB. These describe expected transfer geometry, not AW/W temporal ordering or an expected response timeline. Both AW-before-W and W-before-AW remain legal. Do not feed a fake matching completion from this file; the tested engine must produce completion from its real operation.

## Request-only cases and future VP/RTL replay

request_cases.json includes format and cases; each case carries id, job, regions, address_bits, expected_error and expected_actions. A legal START is a successful control bus access even when job validation ends in ERROR. Invalid requests offer no action and have action_count0; code1/2/3/4/9 matches the installed ABI. Some request fixtures use synthetic [0,2^64) policy to isolate validation precedence; **this is not an approved DMA platform map**. The exact-cap65536 case is descriptor/START-only, not a giant tensor execution vector.

A future VP/RTL harness should: verify schema/length/hash; initialize RAM with A/B plus non-golden sentinel C; program actual CSR halves/dimensions; START; let real engines issue/complete; monitor actions/bursts/handshakes; wait final successful B/DONE; compare observed C bytes/padding and unchanged input regions. Keep expected streams separate from stimulus memory. For rejected requests check actual error/IRQ and absence of traffic. Replay can use this format, but no SystemC/DPI/SV reader or RTL implementation is delivered now.
