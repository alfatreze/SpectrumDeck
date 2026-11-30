# CPU-domain MMIO response capture

11 October 2026. Functional repair candidate; physical timing remains unqualified.

The fitted 32 KiB candidate fails at `mmio_response|response_data[6]` → PicoRV32 `cpuregs_rtl_1_bypass[10]`: 20.402 ns data delay against an 8.928 ns related-clock relationship, −8.239 ns at Slow 85°C. The preceding fast-clock response register directly feeds the supervisor read mux and CPU logic. Source/report evidence is in `research/companion/memory32k/fitted-timing-review.json`.

## Change

`supervisor_mmio.sv` now holds the selected response in fast-domain `fast_data`, then captures it into CPU-domain `response_data`. A CPU-domain `captured` flag publishes permission on the same edge as the word. Ready also requires the original pending request, address match, valid request and no cancellation. The existing production ready register subsequently supplies the CPU acknowledgement.

The fast side holds its data and response tag until the request is consumed or drained. Address replacement/cancellation cannot publish the prior response. Consumption clears capture permission before the next transaction; repeated addresses require a fresh request tag. Asynchronous reset clears CPU data/permission and resets the fast half through its existing release chain, including with a stopped CPU clock.

This adds a capture stage and latency. It retains ordinary setup/hold constraints on every related-clock handoff. It does not turn the interface into an arbitrary asynchronous-clock FIFO. The 32-bit fast-to-CPU capture still needs fitted setup/hold, and request/tag/reset paths remain separately timed. No multicycle or false-path exception was added.

## Verification

`python3 tools/test_supervisor_mmio.py --verilator` passes:

- 202 accepted peripheral-map reads with 207 coherent sampled reference words; held responses, address cancellation, repeated addresses and stopped-clock reset.
- Actual PicoRV32 executes 1,900 changing MMIO reads and 1,900 writes, plus ROM fetches and byte-banked RAM readback, using the production ready block and extracted MMIO wiring.
- Actual native firmware reaches its early startup marker after 8,390 writes. This run performs zero MMIO reads and is startup evidence only, not an asset-loader or launcher test.

The peripheral fixture also requires response publication on a CPU edge. Re-running it with the pinned previous fast-domain implementation fails that assertion. The first negative compilation failed before simulation because GNU make rejected spaces in the workspace path; its log is preserved under `build/mmio-response-test/`. Compilation in an isolated temporary directory then ran and detected the deliberate regression. Source hashes and outputs are in `research/baseline-repair/mmio-cpu-capture/{functional-results,negative-control}.json`.

## Next gates

The timing audit now requires 32 fast-data registers, 32 CPU-response registers and one capture-permission register. It separately reports bank→fast selection, fast→CPU capture, permission, CPU response→PicoRV32 and ready/tag/request paths. Actual Quartus node matching and register clock identities remain map/fitted gates; passing Tcl/functional simulation does not establish them.

Export a fresh immutable candidate after the remaining handoff reviews, map it, inspect these endpoints and compare all failing scopes before fitting. Preserve the earlier 32 KiB fitted inputs and reports. Production ROM/RAM allocation remains 16 KiB. No assembly, deployment, companion call-path integration or Pocket qualification is implied.
