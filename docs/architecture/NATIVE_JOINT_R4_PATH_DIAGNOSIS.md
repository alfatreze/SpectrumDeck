# Native joint-R4 mapped-path diagnosis

Reviewed 28 October 2026 after the isolated R4 map and five dependent audits.
R4 remains rejected; this document is source/path analysis only and does not
authorize a new Quartus run.

## Findings

The failed R4 change is not a localized repair to the measured F6→F0 path.
Against the frozen joint-R2 source, it adds `RegID16`, selects a bank-local
increment/decrement result using a late `AddrA` value, normalizes `AddrA=7`
to bank 0, and replaces the original register-file writer with bank-local
write enables. The VHDL proof covers the selector behavior, but cannot predict
the complete mapped consumer picture.

In the R4 Slow-0C F6→F0 report, the path is 8 logic levels and 10.189 ns data
delay, with −1.526 ns slack. It traverses four `mcode` mux cells, an
`Equal0~3` cell (fanout 18), a second `Equal0~2` cell (fanout 69), then two
flag-D cells before F[0]. The corresponding joint-R2 path has the same first
microcode mux chain, then `Equal0~3` and three F-D cells; it has 8.537 ns data
delay and +0.126 ns slack. The additional equality stage is a measured
netlist-topology difference. Without the Quartus post-map netlist/cell
equations, it is not safe to claim which VHDL predicate it implements or
whether R4's added equality is the sole cause.

The source does establish that `T80_MCode` reads F[6] for conditional
instruction decisions (`is_cc_true` and conditional JR), while the T80 flag
process has multiple prioritized writers/holds for F[0]. Therefore a
F[6]→F[0] control dependence can be real; it is not automatically a false
path or a multi-cycle path. Do not add an exception based on the microcode
cycle or the apparent stability of F[0]. First map each report node back to
the post-map equations and verify the exact capture predicate and all
first-consumption cases.

R4 also changes the main WZ path from the late instruction/decode chain into
`RegAddrA`, then through `ID16ReadAddr` normalization, an indexed bank mux,
and the WZ input mux. The Slow-0C report shows 3.450 ns on the selector input
arc plus two bank mux stages. The WZ and main-register-file comparisons
regress 1.709 and 2.278 ns respectively. This agrees with the source-level
risk: arithmetic was moved into every bank, but the late bank selection still
has to happen before WZ can consume the result. R4 is a poor topology and
should not be repaired by another address-encoding or arithmetic-only sweep.

The FDC RTL is unchanged in R4, yet timeout→seek regresses 1.731 ns at Slow0C
and 1.692 ns at Slow85C; 23 CPU/FDC consumer comparisons exceed the existing
0.8 ns cap across the four corners. Together with +740 estimated ALMs, this
shows that the global mapping/resource changes are materially disturbing
unrelated cones. It does not show an FDC source bug, nor prove that ALM count
alone caused the regressions.

## Next useful step

Before proposing RTL edits, retrieve/retain the Quartus post-map netlist for
both R4 and joint-R2 (or rerun only the read-only netlist export against their
preserved databases if available) and cross-reference the F6→F0 cells to
their exact Boolean inputs and source predicates. Then inspect the complete
flag writer/hold priority and CPU clock-enable, reset/restore, WAIT, and
interrupt/conditional-instruction first-consumption cases. This is a
read-only diagnostic; do not launch a new map/fit until it yields a distinct
source-level hypothesis with bounded equivalence and all-consumer scopes.

The relevant preserved reports are under
`build/native-joint-r4-bank-mux-retrieved/cpu-consumer-review/slow-0C/` and
`build/native-joint-r2-retrieved/cpu-consumer-review/slow-0C/`. Machine gate
results are in
`research/companion/diagnostic-target/native-joint-r4-bank-mux-map-rejected-20261028.json`.
These are unplaced map estimates; neither R2 nor R4 reports physical timing
closure.

## Read-only database query result

The R4 map database remained on the VM (35 MiB `db`, 4.3 MiB incremental
database). A read-only `quartus_sta -t` query reopened it with
`create_timing_netlist -post_map`; it completed in72 seconds, with no map or
fit process. Timing Analyzer exposed the flattened R4 `mcode` mux and equality
pin collections, including the exact `Equal0~3|combout` and
`Equal0~2|combout` names. Its `get_pin_info -net` values were internal IDs such
as `net_34512`; the attempted `get_nets` name lookup did not resolve those IDs
to connected input pins. Therefore this query confirms the mapped cell names
but does not establish their input equations or source-level predicates. The
query script/output and its API-error attempts are retained in the VM's
`/tmp/sd_r4_*_crosswalk.*`. No RTL, SDC, or project source inputs were
changed; STA may have refreshed derived database state. A better-supported
netlist export or Quartus API procedure is still needed for the cell-to-source
crosswalk.

## Addendum — VQM export and source mapping (28 October 2026)

The earlier conclusion above that the Boolean equations were unavailable is
superseded by a successful read-only VQM export from the preserved R4 database.
The exported LUT for `Equal0~2` has mask `8080808080808080` and consumes the
inverted aliases of `Equal0~0`, `Equal0~3`, and `Equal0~1`; its function is
therefore the NOR of those three decode terms. `Equal0~3` consumes the MCode
mux outputs `Mux280~2`, `Mux85~7`, and `Mux205~3`, plus `Equal61~1`, `ISet[1]`,
`TState[1]`, and `ISet[0]`. The surrounding decode LUTs also use IR bits and
additional MCode mux terms. This confirms the added equality stage is part of
microcode/instruction decode feeding the F[0] next-state cone, not an ID16
arithmetic carry. It does not prove the added stage alone caused the timing
regression or authorize simplifying the RTL predicate.

Source constants map `Flag_Z` to bit 6 and `Flag_C` to bit 0. `is_cc_true`
selects Z/NZ and C/NC conditions from those bits, matching the mapped MCode
selector's F[6]/F[0] inputs. The F[0] process has multiple higher-priority
writers and holds, so any optimization still needs the actual enable/priority,
reset/restore, WAIT, IRQ, and first-consumption cases.

The export was invoked with `quartus_cdb --vqm --post_map=on` on the saved map
database and reported a generated “post-fit” netlist, despite its source
project being map-only. Use it as mapped Boolean-netlist evidence only; it is
not placement or routed timing evidence. The exact final DFFE connection for
`F~26`/`F~103` and a corresponding R2 VQM comparison remain unverified. A
follow-up SSH attempt from the local session was blocked before reaching the
VM, so no additional query ran. No source, constraints, or Quartus job changed
in this follow-up.

## Addendum — flag D-input connection completed (28 October 2026)

A short read-only VQM query subsequently succeeded. The non-GS CPU's
`F[0]~I` DFFE has `.d(F~26)`, `.asdata(snap_REG[8]~wirecell)`,
`.sload(snap_REGSet)`, and `.clrn(reset_release...release_pipe[2])`. The `F~26`
LUT consumes `F~25`, `Add10~1`, `F~1`, `F~101`, `F~102`, and `F~103`; `F~103`
consumes inverted `Equal0~2`, `F~17`, `process_0~12`, `PreserveC_r`, `F~100`,
and `F~101`. This closes the saved VQM connectivity from the timing report's
decode cone through the final D input. Snapshot load and reset are separate
control pins on the destination DFFE and are not the same as this ordinary D
path. No new RTL hypothesis follows from connectivity alone: still compare the
R2 mapped cone and prove all source writer priorities and control cases before
any candidate change. The read did not invoke Quartus or modify the VM files.

## Addendum — source writer and stall audit (28 October 2026)

The source writer inventory is now explicit. Asynchronous reset initializes
the full F vector; `DIRSet` loads the full F vector in preference to the
`ClkEn` branch. Within `ClkEn`, carry bit F[0] can be written by LDHLSP,
ADDSPdd, CCF/SCF (mode-specific forms), the BTR-family update, `ExchangeAF`
(whole-vector F<=Fp), ALU writeback when `PreserveC_r='0'`, and finally the
`Read_To_Reg_r="11011"` whole-vector load (in Mode=3 the low nibble is forced
to zero; otherwise the vector comes from `Save_Mux`). VHDL process order
means later overlapping assignments win: ADDSPdd follows LDHLSP; BTR follows
the CCF/SCF block; ALU writeback follows ExchangeAF and can replace carry;
the final read-to-F load follows ALU writeback and can replace the entire
vector. Otherwise F[0] holds. This inventory is source-derived, not a proof
that all these enables can overlap in reachable operation.

`ClkEn` is `CEN and not BusAck`. WAIT controls T-state advancement, so it can
change when TState-qualified writers fire; it does not replace the outer
`ClkEn` gate. The destination DFFE also has a distinct snapshot-load path
(`sload`/`asdata`) and
reset-release clear. Thus the timing path analyzed here is the ordinary
register D cone; the exceptional restore/reset pins and protocol holds must
be audited separately. No source rewrite is justified yet: the missing proof
is which F[0] writer predicates and conditional consumers can coincide under
WAIT, interrupt entry/return, and restore, together with the R2 mapped cone.
