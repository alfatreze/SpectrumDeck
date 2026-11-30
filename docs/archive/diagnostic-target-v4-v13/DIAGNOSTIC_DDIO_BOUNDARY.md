# Diagnostic video DDIO boundary

15 October 2026. Source and V11 mapped clock evidence; no physical fit or new constraint.

The configured diagnostic top preserves the three original APF DDIO instance connection blocks exactly after whitespace normalization. RGB bits23:12 feed the high-edge input and bits11:0 the low-edge input of `isco`. `iscc` repeats VS/HS/DE/skip on both inputs. `isclk` uses high=1/low=0 with the90°pixel clock to forward the receiver clock. All three output enables are tied high.

The hash-verified V11 clock inventory contains exactly34DDIO edge registers:

| Instance | Used output bits | Mapped edge registers | Clock |
|---|---:|---:|---|
| isco / RGB | 12 | 24 | pixel phase0 |
| iscc / control | 4 | 8 | pixel phase0 |
| isclk / forwarded clock | 1 | 2 | pixel phase90 |

Each used bit has one DFFLO and one DFFHI0 entry. Both clocks share the same modeled fractional PLL master and81.359ns period; reported rising edges are0.000ns and20.339ns. The reviewer rejects a deliberately changed forwarded-clock ownership entry. This is an in-memory negative inventory probe, not a hardware mutation.

The common vendor wrapper is12bits wide even for the four-bit control and one-bit clock instances. The map reports zero padding of unused input bits and unused higher output bits. Its permanently enabled tri-state warnings agree with source OE=1. These warnings alone do not establish a new defect, and their presence is retained. Mapped edge-register counts match the used widths. Fitted atom-to-pin connectivity and output-enable implementation still require inspection.

For either alternating data edge, let T be the pixel period, phi the following forwarded-clock sampling phase, and delta the data-path delay minus forwarded-clock-path delay (including the corresponding board difference). Under a receiver sampling that edge, the nominal setup envelope is `phi - delta - receiver_setup`; the hold envelope to the next data transition is `T/2 - phi + delta_next - receiver_hold`. Clock uncertainty, duty-cycle/phase error and actual edge-specific delays must be included. With the rounded mapped values and zero differential delay, the ideal envelopes are about20.339ns and20.341ns before receiver requirements. These are arithmetic envelopes, not measured margins or chosen output delays.

An eventual constraint must cover both DDR edges and keep the data and forwarded clocks related. A board/receiver requirement cannot be reconstructed from an empty inherited I/O SDC. No generated clock on `scal_clk`, output delay, false path or asynchronous clock group was emitted by this review. The pre-fit modeled frequency discrepancy remains separate from realized PLL settings.

Evidence: `research/companion/diagnostic-target/ddio-boundary-v11-results.json` and its negative result. They bind all57frozen input hashes, archived clock reports, the configured top and original APF connection blocks. The reviewer initially looked for an original APF top file in the extracted manifest; that file is represented by `diagnostic/configured_top.v`, so the check was corrected to compare the actual configured instance blocks against the original source. The initial reviewer is preserved in `build/diagnostic-ddio-boundary-setup/tool-at-run.py`. No source/export change was required.
