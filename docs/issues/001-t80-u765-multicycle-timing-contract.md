# Issue 001: T80 and u765 Multicycle Timing Contract

- **Status:** Open (blocking M0 timing closure; Quartus hold active)
- **Observed:** Full-core fit `A2` failed all 4 timing corners under strict single-cycle 112 MHz constraints (`T80` `F[6]->F[0]` `-2.787 ns`, `IR3->IncDecZ` `-10.732 ns` mapped; `u765` `byte_count/sector_size->state` and `timeout->seek` `-0.985 ns`). Subsequent `R3`–`R19` combinational rewrites all failed consumer or pre-map gates while swinging wildly on unplaced map noise.
- **Expected:** `ce_cpu_p` (~3.5–14 MHz) and `ce_u765` are multi-cycle clock enables inside the 112 MHz fabric. Their launch-to-capture spacing should be formally proved and constrained via narrow, endpoint-verified `set_multicycle_path` rules in `src/fpga/core/core_constraints.sdc` (`# PROVED-BY:`).
- **Evidence / History:** `docs/architecture/NATIVE_FULLCORE_MEASUREMENT.md`, `docs/archive/timing-experiments-r1-r19/`.
- **Next Step:** Author SymbiYosys `ifdef FORMAL` proofs of `ce_cpu_p`/`ce_u765` cadence and reset/wait/IRQ edge behavior; gate `.map.rpt` strictly on structural invariants before running one clean fit.
