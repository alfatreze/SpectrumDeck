# Snapshot header decode repair

10 October 2026. The revised loader passes differential simulation and is queued for synthesis after the SAA revision. No physical timing improvement is yet established.

The download revision's post-map report estimates −2.743 ns setup from `guest_addr[1]` into `snap_hdrlen[7]`, with eight logic levels. The original code applies a variable full-address/header-length comparison, then a low-seven-bit address case, before updating header length.

The two header-length writes now have independent constant-address predicates. Byte 12 selects the extended-header default of 87 when the stored PC is zero. Byte 30 stores the original eight-bit `32 + data` result. Their validity tests compare header length against constants, rather than comparing the variable address against header length in the header-length update path. Initial download setup and assignment priority are retained; the other register and decompression logic is unchanged.

Compatibility includes the original decode's aliases: addresses 140 and 158 can select the same writes when a long header permits them. Short headers, eight-bit length overflow, full-address bounds and SNA exclusion retain their original behavior. This repair does not add format validation or silently reinterpret malformed input.

## Evidence

`tests/reference/snap_loader_original.sv` preserves the upstream loader at commit `e1c5b61163b1cc8e4bc75421dc0a64921548ec5b`, with only its module name changed. Both old and new sources receive the same stimulus. Icarus wrappers adapt output/declaration syntax without changing the decode or memory FSMs.

The new fixture passes 504,163 cycle comparisons over 123,745 input bytes. It compares every public output plus header length and v1 mode, including unknown-state equality during startup. Coverage includes all 256 extended-header length bytes, wraparound, valid low-bit aliases, out-of-range addresses, complete uncompressed 48K Z80 and SNA snapshots, v1 ED literals/RLE/termination and pseudorandom RAM-ready stalls. Each complete snapshot independently requires 49,152 memory-write pulses and a fully known CPU register vector. These checks cover synthetic files; they do not establish all format/model compatibility.

All eleven RTL fixture types pass in thirteen executions, including three SAA phases. No new timing exception or transaction latency is added. TimeQuest reports setup and hold into the actual header-length registers and fails the audit if those endpoints are missing.

The immutable 189-input snapshot is queued at `/tmp/spectrumdeck-header-repair-20261010.bQJKym`, driver 769586, after the SAA synthesis/post-map gate. Check the new path structure and estimate before any full fit. Evidence resides under `research/baseline-repair/snapshot-header-repair/`.

## Remaining download path

The reported −2.117 ns SDRAM saved-address path starts at `guest_download`, passes through ROM selection with fanout 87 and another selector, and ends at the saved-address register enable. Its reported failure is therefore also a control/selection path; ROM address arithmetic alone would not resolve that trace. Next review: capture the ROM route predicate with the existing transaction tuple, measure its source-to-capture timing, and preserve the memory request/ready and read-hit behavior. Other address arithmetic and guest masters still require their own path review. Post-map estimates remain diagnostic; all-corner fitted timing and Pocket validation are open.
