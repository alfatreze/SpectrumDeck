# Matched ROM-route capture

10 October 2026. Simulation passes; synthesis/post-map analysis is queued after the snapshot-header revision. No fitted timing improvement is yet established.

The download revision's estimated −2.117 ns saved-address path starts at `guest_download`, passes through combinational ROM selection (fanout 87) and another selector, and ends at the SDRAM saved-address enable. Address arithmetic alone does not shorten that control path.

`ioctl_guest_port` now captures `guest_rom_load = download && (id == 0x0200)` on the same edge as the existing data/address/write/id/index tuple. The core's ROM route consumes this register. Reset clears it with the tuple. It remains equivalent to decoding the captured download and ID, with no additional transaction latency. The offset, memory priority mux, SDRAM request/ready/read-hit behavior and other masters are unchanged.

This moves the identity decode into the source-to-capture path and makes a register drive the downstream route. It does not guarantee improved physical slack: source capture now includes a 16-bit identity comparison, and high-fanout routing still needs placement. Ordinary related-clock setup/hold applies; no exception is added. TimeQuest requires the registered predicate and reports timing into it and from it to consumers.

## Verification

All twelve RTL fixture types pass in fourteen executions. The actual IOCTL/guest-port/memory-mux/SDRAM fixture now uses the registered predicate and checks it against the captured tuple, retaining byte/block, held-write, error and reset regressions.

A separate fixture compares the actual memory mux driven by the original combinational decode versus the new register, on the same captured tuple. It passes 134,161 comparisons, exercises all 65,536 IDs with download both active and inactive, 1,029 active ROM cycles, back-to-back route transitions, held writes, upper offset carries and reset while selected. Address/data/read/write outputs remain equal, including startup unknowns. The synthetic fast-changing input trace checks functional matching rather than analog sampling margins.

Other active machine masters are held idle in this wrapper. Full guest arbitration, real SD/ROM files, SDRAM electrical behavior, fitted timing and Pocket validation remain open. The new register adds one logical state bit; synthesis and fitted resource use must be measured rather than inferred from that count.

The immutable 189-input snapshot was queued at 20:30:24 UTC under `/tmp/spectrumdeck-rom-route-repair-20261010.m1pu8L`, driver 770179. It waits for snapshot-header map/post-map completion and performs synthesis plus endpoint/clock diagnostics only. Evidence is archived in `research/baseline-repair/rom-route-repair/`. Inspect both capture and consumer estimates before a revised all-corner fit.
