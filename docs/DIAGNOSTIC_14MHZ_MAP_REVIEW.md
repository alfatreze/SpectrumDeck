# Isolated14MHz diagnostic candidate V12

15 October2026. V12 advances14MHz from a software model to a generated and mapped clock candidate. No fit, assembly, card copy or deployment occurred. The timer remains paused.

The newly linked marker-free entrypoint uses13796ROM bytes and2612global bytes. A reset-aware ideal14MHz replay on preserved V11 diagnostic RTL, with only the timebase parameter changed, passes41APFcommands, cancellation/late drain/retry, same-size remount and three complete independent frame oracles (230400pixels). Observed stack high-water is672bytes; maximum observed loop function interval is90889cycles for this finite247-byte catalog. The separate full-page stress profile remains the relevant larger-workload measurement.

Installed Lite25.1 Cyclone V generation accepts112/56/14MHz outputs from74.25MHz. The generated vendor RTL differs from the frozen112/56/7MHz wrapper only in requested output2 frequency. All generated outputs and the vendor worker/tool hashes are retained. The candidate QIP removes exactly one generated self-reference, following the prior reviewed procedure. Vendor RTL is not hand-edited. The initially overstrict changed-file guard expected CMP to change; its port declaration was identical, so the expected delta was corrected. The failed preparation and tool are preserved.

V12 clones V11 and changes the firmware initializer, diagnostic timebase parameter, generated supervisor PLL RTL/QIP/SOPC metadata and explicit root configuration. Font, pin bindings, strict SDC, APF source and prior exports remain unchanged. All57project inputs and107archived evidence files verify. Archive SHA256:48ff6b0fd26dd9bcbb527c9965bcb0d112b3bcfbe44ab2117a031b6ea774070c.

| Mapped evidence | V12 result |
|---|---|
| Supervisor clock | 14.0MHz modeled,71.431ns period |
| Other clock rows | Identical to V11 |
| Existing logical register clock assignments | All13866unchanged |
| Added register | Millisecond counter `cycles[13]` only |
| Mapped registers | 12937, +1 |
| Block memory / DSP / PLL | 274432bits /1 /2, unchanged |
| RAM summary / actual clock pins | Nine groups /320pins, unchanged ownership |
| PAD startup | All86selected FFs retain LOW/dont-care=0 |
| Strict CPU self-domain setup/hold | +53.282/+0.049ns, default-corner unplaced |

The worst reported CPU self-domain setup path is Pico's decoder-trigger to64-bit instruction-count register, with17.887ns data delay. This is an observation of this mapped candidate, not a fitted maximum-frequency rating. It provides no reason to increase beyond14MHz before physical qualification. Optional counter configuration could be reviewed later if a higher-rate experiment becomes justified; no CPU parameter changed here.

The global strict estimates remain failing: setup−14.887ns, hold−15.578ns, recovery+2.631ns and removal−4.032ns. Worst setup is display-mailbox acknowledge toggle to first synchronizer stage; worst hold is held display data to destination capture. Earlier scoped CDC/reset/payload proposals were deliberately not imported. Their scopes and absolute timing bounds must be rebound to14MHz, including the smaller four-destination-period envelope. Ordinary SPI and active external-I/O requirements remain unresolved. Positive CPU-domain estimates do not close those interfaces.

Coverage remains identical: no generic missing/multiple clocks, loops or latches; four input and214output delay gaps remain. Previously documented internal PLL-model questions, fitted RAM packing/synchronizer placement, effective constraints and all physical corners remain review gates. The reported14.0MHz is a pre-fit timing model, not a device frequency/phase observation.

The map/strict flow took441.57seconds, clock review63.61seconds and CPU/RAM supplement80.95seconds. All own jobs completed; do not poll the completed roots again. Next rebind the narrow CDC/reset/payload proposal to V12 and qualify remaining ordinary/external paths before choosing a physical-fit experiment. Report a measured-reference runtime estimate before any fit.

Evidence: `14mhz-pll-generation-review.json`, `diagnostic-firmware-14mhz-build-results.json`, `diagnostic-14mhz-entrypoint-results.json`, `project-export-v12-results.json`, `map-review-v12.json`, `14mhz-map-comparison-results.json` and `map-v12-launch.json`; raw`build/diagnostic-map-v12-retrieved`. VM root`/tmp/spectrumdeck-diagnostic-supervisor14-v12-20261015.fzcdo6yt` is preserved. No production clock or existing frozen reference was changed.
