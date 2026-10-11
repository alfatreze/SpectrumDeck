# M0 clock and timing review — 10 October 2026

This is an intermediate audit, not timing sign-off. Source provenance: upstream `e1c5b61163b1cc8e4bc75421dc0a64921548ec5b`; corrected M10K ROM map completed under Quartus Lite 25.1. The map snapshot remains archived separately. The later input manifest changes only the user SDC and two reporting/build scripts, so the same synthesized logic can be used for fitting.

## Changes submitted for TimeQuest validation

- User SDC loads once through APF; redundant `derive_pll_clocks` removed from user file because APF already derives them.
- `ce_7mp`, `pix_clk`, `pix_clk_90` derive from actual divider register clock pins, with edge lists `{1 3 33}`, `{1 17 33}`, `{9 25 41}`. The first post-map probe matched these pins and confirmed the supervisor pulse. Physical clock routing and output interface timing require a fit.
- Related main PLL outputs at 112/56 MHz and their descendants stay in the `clk_74a` family. The prior asynchronous grouping hid valid inter-output timing paths. Separate bridge and `clk_74b` clock families retain asynchronous grouping; crossing implementation still needs inspection.
- Remove blanket 56→112 MHz setup/hold multicycle constraints. The destination can capture every 112 MHz edge; an exception needs path-specific enable evidence.
- Remove blanket PicoRV32 setup/hold multicycle constraints. Pico registers advance every native `ce_7mp` edge; memory ready wait states do not justify relaxing arbitrary register paths.
- Remove the fabricated fixed 3.5 MHz base clock on `ULA.CPUClk`: initial direct RTL search missed its indirect path through ce_cpu_p to pause_z80. Revised TimeQuest exposed one unclocked pause endpoint; the new parent-clock-enable repair must remove that path on resynthesis.
- Derive clock uncertainty after the user generated clocks have been declared.

## Remaining exception/interface audit

| Scope | Disposition and evidence needed |
|---|---|
| T80 `cpu` from/to, setup 2 / hold 1 | Retained provisionally. Physical clock is `clk_sys`; CEN_p/CEN_n depend on turbo and pause. Prove minimum launch/capture spacing for each affected endpoint in all turbo modes, including pause which ORs into CEN_p. Narrow or remove unsupported exceptions. |
| Tape, disk buffers/layout/state, u765 counters | Retained provisionally. Identify actual clock/enable of every wildcard match, inspect enable-independent logic, and distinguish data transfers from control. RPM setup 8 / hold 7 needs its own proof. |
| TurboSound/SAA1099 destination setup 2 / hold 1 | Retained provisionally. Both run on 56 MHz with enables; blanket hierarchy exceptions may include registers which run each edge. Inspect internals and cross-domain bus sampling. |
| Reset, model/configuration, pause false paths | Retained provisionally. Check synchronization/recovery/removal and stable configuration handoff; reset intent does not itself justify all false paths. |
| ULA→OSD false path | Retained provisionally. Identify precise ignored endpoints and independent read-port ownership. |
| `pause_z80` clocked by `posedge ce_cpu_p` | Revised post-map TimeQuest confirms CPUClk feeds this clock tree. Replaced the latch with posedge clk_sys / if(ce_cpu_p). Stable-request enable handoff passes 50,000 comparisons and 117 pause/release requests across five modes. Same-enable writes now have an explicit next-parent-edge contract; guest instruction/device regression is still required. |
| Async families / APF transfers / audio | Async grouping is not evidence of CDC safety. Review synchronizers, handshakes and multi-bit stable-data contracts separately. |
| External bridge, SDRAM, CRAM, video pins | First post-map coverage has 28 inputs and 214 outputs without delay constraints. This count includes unused/bidirectional pins and differs from fitted endpoint counts. Classify active ports; use actual Pocket/APF device timing for min/max delays, never invented values or a blanket output false path. |
| PLL startup/loss of lock | Quartus warns about reset/locked connections. Audit deterministic startup and relock; device testing required. |

M0 remains open until all relevant exceptions and I/O paths are justified, every required fitted timing corner passes, and the corrected baseline runs on a Pocket. A successful TimeQuest command only establishes that reports were generated; post-map slack is an estimate.


## Results of the revised audit (before pause RTL repair)

The command completes, loads the user SDC once, matches six divider pins and confirms all three generated waveforms/master relationships. A first attempt used a get_clocks option unsupported by this installed Lite version; corrected to explicit clock-family patterns and reran. Both logs are preserved.

Coverage now reports one unclocked endpoint (pause_z80), no multiple/generated-clock issues, 28 inputs and 214 outputs lacking delay constraints. The automated flow correctly rejects this report before fitting. CPUClk's indirect clock consumer is an important correction to the earlier direct-source search.

Post-map worst setup is -11.648 ns from img_mounted[1] in the supervisor domain to ULA configuration/palette registers in the 112 MHz domain. This is an estimated pre-fit delay, not a fitted failure or closure claim. These newly visible crossings require detailed fitted-path review; do not restore false asynchronous relationships to hide them.

Quartus rewrites only LAST_QUARTUS_VERSION in its working QSF from 18.1.0 to 25.1std.0; the tool-written QSF is archived. The fresh candidate verifies every input hash before invocation and allows tool-owned working metadata changes afterward. The original source manifest remains the provenance record.
