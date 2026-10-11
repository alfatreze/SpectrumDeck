# TAP navigation timing repair

The strict fitted predecessor fails an indexed block-list lookup followed by subtraction from size, from blk_num into addr. Tape readiness reset bypasses CE, preventing a blanket enabled-playback timing claim.

The corrected TAP previous-block branch captures the selected remaining-byte count and tape size, then commits their subtraction on a later system edge after the old refresh/read window ends. A pending seek suppresses external reads and playback CE execution. Commit discards buffered old data, clears the request/header phase and restarts block parsing at the committed address. Unload and mode changes cancel pending navigation. No additional data multicycle is added. Original GPL-3.0-or-later notices remain; original SpectrumDeck test tooling is MIT.

Verilator 5.052 tests the actual TAP module with internal state seeded: all 32 block indices and both navigation branches, four stalled refresh edges, CE-off commit, first post-commit read, three arithmetic boundaries, unload and mode cancellation. All 67 navigation cases pass. Another 10,000 TAP/CSW edges match the pinned original RTL at 76d8c4b outside previous-block navigation. TZX VHDL is stubbed in these fixtures, so TZX playback is not qualified. Evidence: research/baseline-repair/tape-seek-repair/functional-results.json. Reproduce with python3 tools/test_tape_seek.py; temporary paths avoid Verilator's Make restriction on spaces.

Next synthesize an immutable candidate and inspect actual lookup/arithmetic register collections. Estimates cannot establish fitted timing closure. Later baseline/strict all-corner audits must assess this boundary and unrelated paths; actual refresh/SDRAM and Pocket playback remain hardware gates. Map/audit estimate: 15–25 minutes from prior 16m33s/16m38s completed runs. No fit or assembly is authorized by these simulation results alone.

## Completed map review

Candidate `/tmp/spectrumdeck-tape-seek-20261011.zj9nlofk` completed map/audit at 05:30:04 UTC in 16m45s. The mapped lookup and address collections each contain 25 registers. Registers increased by 53 to 14,968; memory bits, DSP and PLL counts remain unchanged. All 197 exported inputs were verified after completion; only the reviewed LAST_QUARTUS_VERSION metadata/line endings in QSF changed. All 82 retrieved report hashes match the VM.

Baseline estimated lookup setup −2.401 ns is a `mod[1]` control path from the generated supervisor domain into seek_remaining, with unassigned routing delays, rather than the old indexed-lookup/subtraction data path. Lookup hold +1.334 ns; arithmetic setup +9.523 ns and hold +0.772 ns still include applicable legacy constraints. These figures are diagnostics, not physical closure. Summary: research/baseline-repair/tape-seek-repair/post-map-review.json.

A separate strict/proposed data-pin audit removes 36 broad multicycles and evaluates only MCycle-to-F and byte-count-to-seek-position two-edge relationships. The first audit failed closed because MCycle* also matched MCycles (six registers instead of three). Failed reports remain intact; recovery uses exact MCycle[*] matching and a separate output directory. No production data exception has been applied. Review exact pin counts, names, clock relationships, hold edges, and unchanged CPU recovery/removal before any constraint revision.

## Strict lookup review and index-stage correction

The recovered strict/proposed audit completed at 05:44:26 UTC, with 197 unchanged inputs and 39 verified report hashes. Exact scopes: three MCycle registers, eight F data pins, sixteen byte-count registers and 32 seek data pins. Proposed two-edge data-only constraints yield CPU flag setup +1.238 ns/hold +3.773 ns and disk seek setup +6.594 ns/hold +0.819 ns. Hold relationships remain 0.000 ns; CPU reset recovery/removal remain +2.859/+5.318 ns. Proposals remain diagnostic. Global estimates still fail on unplaced reset/control relationships.

Strict tape lookup now exposes blk_num-to-seek_remaining at −4.542 ns, while the separated subtraction passes at +0.595 ns. Added a five-bit index stage and a lookup-pending flag: issue captures index/size, the next system edge captures the selected block count, and a subsequent idle refresh edge commits subtraction. Pending inhibition covers every stage; unload/mode cancellation precedes lookup and commit. This removes decrement/select-index logic from the array lookup edge. Tests distinguish current/previous entries, check the added idle lookup edge, and still pass 67 navigation cases plus 10,000 non-navigation TAP/CSW equivalence edges. Evidence `index-stage-functional-results.json`; old candidates remain immutable.

Next index-stage map/audit estimate 15–25 minutes, based on the previous 16m45s run. Review all five index registers and lookup/arithmetic scopes under strict diagnostics before considering another fit. No physical timing verdict is inferred from these estimates.
