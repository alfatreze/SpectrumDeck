# Enabled-path timing review in progress

11 October 2026. Source review accompanies the completed fitted baseline and strict audits. This document proposes proof boundaries; it does not authorize a new timing exception or qualify a release. The strict input removes 36 legacy multicycle lines while retaining existing false paths and I/O gaps, so it is diagnostic rather than a complete exception-free sign-off.

## u765 weak-sector arithmetic

The fitted baseline's worst setup path is `i_bytes_to_read` to `i_seek_pos`, within `COMMAND_RW_DATA_EXEC_WEAK` in `u765.sv`. Both registers' functional updates occur inside the controller's `else if (ce)` branch. In production, `ce` is `ce_u765` from `core_top.sv`, registered from the free-running counter, turbo mask and CPU enable.

Every assigned turbo mask (31, 15, 7, 3, 1) has bit zero set, including the initial value. Therefore the enable cannot assert for adjacent counter values: one of each adjacent pair has bit zero set. Changing between these masks or changing CPU enable cannot eliminate this odd-counter suppression. The registered enable shifts the pattern by one edge without reducing separation. This gives a source-based lead for a narrowly scoped two-cycle setup / one-cycle hold pair **between these two enabled register groups**, rather than the previously removed hierarchy-wide u765 destination exception.

Before applying it: inventory every assignment to both groups and reset behavior, test production enable transitions and stalled/weak-sector execution, inspect exact synthesized/fitted source/destination collections and hold-edge relationship, and retain normal timing on other fanout. One gated destination alone is insufficient if its source can change on the intervening edge. The weak-sector equality logic and sector-size update are separate scopes; no exemption is inferred for them from this specific path. A behavior-preserving arithmetic/FSM pipeline remains the fallback where a valid stability proof is unavailable.

## Tape hierarchy exception

`tape.sv` mixes enabled playback with logic that runs on every system edge: request/read completion, available/active bookkeeping and TZX address/count updates occur before the playback CE branch. Its stub logic also samples bus/download controls without that CE guard. Thus the current blanket `-from {ic|tape|*}` two-cycle claim does not follow from `ce_tape` spacing. Classify the actual strict failing endpoints by their owning update branches; retain ordinary timing for ungated paths and transfers to unrelated capture events.

## CPU hierarchy exception

T80pa alternates `CEN_pol` across positive and negative enable events and captures input data at a particular machine-cycle phase. This provides a lead for internal CPU cadence proofs, but not a blanket guarantee for every register or CPU-to-peripheral/ULA path. Review source and destination together, including contention, WAIT, turbo changes and reset. Do not use the wrapper's effective CLK/2 comment as sufficient proof for all `-from` and `-to` hierarchy matches.

## Turbosound hierarchy exception

The Turbosound wrapper captures reset, bus control and data on every `CLK` edge, outside the downstream YM enable. Its CPU/audio crossing and local capture pipeline require their own stability/reset contract. The generic destination two-cycle rule cannot be justified solely by `ce_ym`; separate always-clocked wrapper registers from enabled audio internals and review strict endpoint evidence. No change is made to the frozen candidate.

## Remaining memory boundaries

The fitted supervisor ROM setup and bridge-buffer hold failures involve normally timed, related system/divided-CPU clocks. They are not CE exceptions or asynchronous payloads. Follow the measured read-address/data/ready lifetime, preserve single accepted CPU reads and IOCTL byte ordering, and test actual PicoRV32/bridge-buffer transactions before choosing a clock, staging or response-handshake correction. No ad hoc delay padding or false path is proposed.

## Strict reset recovery

The Slow 85C strict recovery report contains ten violations, worst −0.068 ns, from supervisor-domain `Fn[11]~DUPLICATE` into guest T80 asynchronous reset pins (`R`, `MCycle`, `IR`). Baseline recovery is positive because its retained CPU hierarchy multicycle rules affect this relationship. Reset deassertion is not an enabled data update and requires its own destination-domain synchronization/qualification review. Keep assertion immediate and examine every reset producer, rather than reapplying a broad CPU exception to hide recovery. The memory read-clock repair does not address this reset path.

## Cadence evidence and path-specific limits (03:39 UTC review)

`tools/test_enable_cadence.py` extracts the production counter/registered peripheral enable statements and turbo selector. Its Boolean separation check exhausts all 64 phases, all 25 legal mask transitions and all four independent CPU-enable transitions (6,400 pairs). The actual extracted RTL also passes those pairs plus all 32 tape/speed-selector combinations, with 12,801 sampled edges. The initializer and selector masks are checked against the supported set `{1,3,7,15,31}`. This proves the peripheral-enable spacing property for those inputs; it does **not** prove controller behavior, path sensitization or physical timing. Evidence includes the exact `core_top.sv` hash in `research/baseline-repair/enable-cadence/results.json`.

Source review of T80pa finds `CEN = CEN_p and not CEN_pol`; an accepted positive enable sets `CEN_pol` and only a later edge can clear it through the negative-enable branch. Consequently the internal CPU enable cannot accept positive events on adjacent system edges, even when both external enables are high. `ClkEn` additionally masks `BusAck`. However, T80's register process has `DIRSet` ahead of `ClkEn`, loading `F` from the snapshot register bus on any edge. Its main machine-cycle process also has a separate `DIRSet` branch. A candidate exception from `MCycle` to `F` needs a **sensitization proof**: normal F updates require `ClkEn`, while snapshot F updates select `DIR` instead of the MCycle-dependent logic. The generic claim that every destination register is enable-gated is false. No CPU multicycle rule has been added or approved by this source inspection.

The tape critical `blk_num` -> `addr` path traverses an indexed block-list lookup and subtraction during previous-block navigation. `blk_num` updates under the playback enable, while `addr` also updates on ungated TZX-loop/completion branches. A narrow exception would need to establish that every path from this particular producer into the address mux is sensitized only on adequately spaced navigation edges, including reset, mode switches and ready transitions. Alternatively, stage the block-list read and seek arithmetic with an explicit pending-seek state that prevents a read request from consuming the old address. A new arithmetic stage cannot simply delay `addr` while leaving the existing read handshake active.

## Actual CPU cadence and register observations (04:24 UTC continuation)

`tools/test_t80_enable_cadence.py` runs the actual six T80 VHDL sources with test-only assertions inserted into temporary copies; production VHDL is unchanged. GHDL 1.0.0 mcode passes 20,001 system edges, with 5,992 arithmetic fetch samples and 1,127 flag changes. Stimulus includes simultaneous positive/negative enables, pause, WAIT, BUSRQ, snapshot DIRSet and repeated reset. Assertions prohibit adjacent internal positive enables, require F to hold without ClkEn/DIRSet, require snapshot F to select DIR directly, and require MCycle to hold during DIRSet or inactive CEN. Startup metavalue warnings remain in the evidence. All seven original source hashes match locally; evidence is `research/baseline-repair/t80-enable-cadence/results.json`.

The runner also checks the exact positive-event branch before deriving its successor property. Its 16 successor combinations are a source-derived Boolean check, **not** a formal HDL proof. In the reviewed T80 source, the five MCycle assignments comprise asynchronous reset plus four functional assignments under CEN in the non-DIRSet branch. The F process selects reset first, then DIRSet, then ClkEn for normal updates. Therefore the snapshot bypass does not select the MCycle-dependent F data cone. Simulation confirms these selection/holding properties over the stated stimulus; it does not exhaust all instructions or prove every synthesized fan-in path.

Before a narrow MCycle-to-F exception, inspect the mapped collections and every relevant data/control arc, confirm the two-edge relationship for the actual normal path, and pair setup with the appropriate hold constraint. Reset, DIR payload and unrelated CPU fanout must remain separately timed. No constraint was changed by this test.

## Reset-sensitive tape boundary (04:54 UTC review)

Tape's `blk_num` and `blk_list` reset assignments run under `~tape_ready`, outside CE. The navigation address mux can consume them on the next CE edge after ready returns. Thus the earlier enabled-playback proof alone does not prove a two-edge launch/capture relationship across readiness transitions: a reset assignment can occur on a disabled edge immediately preceding an enabled navigation edge. Whether production controls prevent sensitization needs a separate contract and actual transition tests; no such contract is assumed. Prefer an explicitly staged navigation lookup/arithmetic with read requests held until the new seek is committed if that contract cannot be proven.

By contrast, the reviewed u765 reset branch does not assign `i_bytes_to_read` or `i_seek_pos`; all their assignments are in the CE branch. Its reset controls and other fanout still need separate timing classification, but the tape reset counterexample must not be generalized to those two disk-controller register groups.

## Actual u765 weak-sector and register hold evidence (05:24 UTC continuation)

`tools/test_u765_weak.py` runs the actual u765 controller, dual-port buffer and track-time ROM in Verilator 5.052. A temporary local block name exposes state for seeding without changing production RTL. It passes 126 combinations of drive, byte length (128 through 8192), weak-sector multiplicity (2/3/4) and selected version, including 32-bit seek wrap. Disabled intervening edges retain both groups; the always-clocked reset branch and first disabled post-reset edge also retain them. Thirty-two write-consumption boundaries verify enabled seek increment/byte decrement and disabled hold. No controller memory or ROM stubs are used.

Source review inventories byte-count assignments at 760, 856, 878 and seek-position assignments at 712, 769, 790, 854, 876; all occur in the FDC CE branch. The runner fails closed if their count or placement before CE changes, but this lexical guard does not replace control-flow review. Combined with the separately tested production enable spacing, this supports a narrow data relationship from i_bytes_to_read to i_seek_pos. Before applying a two-cycle setup/one-cycle hold pair, query the actual source registers and destination **data pins**, verify counts and launch/latch clocks, examine hold edges and preserve normal timing on other consumers. No broad u765 destination exception follows.

Evidence: `research/baseline-repair/u765-enable-proof/functional-results.json`. Fixture seeds internal execution states and is not complete DSK ingestion, drive compatibility or APF transport qualification. The evidence does not establish physical timing closure.

## Mapped data-pin proposal review (05:54 UTC)

Exact diagnostic scopes match 3 MCycle registers, 8 F data pins, 16 byte-count registers and 32 seek-position data pins; source names and hashes are retained in `research/baseline-repair/tape-seek-repair/enabled-data-review.json`. With two-cycle setup/one-cycle hold pairs limited to those data endpoints, CPU flag setup changes −7.690 to +1.238 ns; disk seek setup changes −2.334 to +6.594 ns. Hold slacks remain +3.773/+0.819 ns with zero hold relationship. CPU reset recovery/removal remain unchanged. The tool accepted these constraints without scope warnings. This validates mapped scope and edge relationships for the reviewed default corner, alongside the earlier source/functional proofs. It does not justify broader fanout or all-corner physical closure; no production data multicycle is added here.

## Physical narrow u765 qualification (21:49 UTC)

The unchanged fitted PLL/OSD candidate now has an independently verified four-corner strict/proposed disk-data comparison:98 report hashes/204 inputs, exact16 byte-count sources and32 seek **data pins**, source names recorded in fitted-enabled-review.json. Two-cycle setup/one-cycle hold changes disk setup from-.767ns to+8.161ns atSlow0 and-.594ns to+8.334ns atSlow85; Fast corners also pass. Minimum hold+.796ns is unchanged; global recovery/removal and CPU relations are unchanged. The exact frozen core_top enable extraction was rerun:6400 transitions,32 selectors,12801edges pass, and its hash matches the fitted vector. Actual u765 weak-sector/reset/disabled/write tests use the same u765 hash.

This combination supports the candidate-only qualified-u765-data.sdc fragment in research/companion/supervisor-osd-port/audit-recovery. It is not loaded into production or the frozen fit. Next candidate may explicitly integrate it with provenance; a new physical build still needs scope/edge/coverage review. The strict-generation helper currently removes every set_multicycle_path line, including newly justified data constraints: preserve a separate qualified-data comparison rather than presenting its total-removal diagnostic as a release timing requirement.

CPU remains independent: IR→F setup-6.308/-6.054ns and IR→IncDecZ-5.921/-5.925ns atSlow0/Slow85, unchanged by the disk proposal. Normal IR and destination update cadence has a source lead; F's DIRSet branch selects DIR independently, while IncDecZ's process has no reset guard. Need actual reset/restore/WAIT/simultaneous-enable sensitization and first-capture proof before a data constraint. Do not extend the earlier MCycle→F scope to IR by analogy. PSG→CPU read-data capture also needs its own source-stability/read-latch contract.
