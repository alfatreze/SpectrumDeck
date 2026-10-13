# Standalone diagnostic raster

13 October 2026. `companion_diagnostic_raster.sv` implements an isolated
320×240 raster for the companion diagnostic. It has no guest timing inputs and
is not instantiated in production or a complete diagnostic top.

The reviewed local Analogue template (`core_top.template.v`, video generation
section) uses 400 pixel clocks per line and 512 lines per frame at 12.288 MHz.
The skill's video reference requires single-cycle VS/HS, HS at least three
clocks after VS, gaps around active DE, and zero RGB outside DE except deliberate
sideband words. This implementation chooses HS at clock 4 and active origin
(16,16), leaving ample blanking on both sides. It emits 320 active pixels on
240 lines, a VS at (0,0), one HS on every line, SKIP=0 and zero sideband words
(default scaler slot 0, progressive frame flags). At the configured frequency,
400×512 clocks calculate to 60 Hz. This is not a measured frequency.

`PIXEL_HZ=0` disables output. Only explicit 12288000 enables this fixed geometry.
The caller must provide the actual reviewed pixel clock and 90-degree APF
clock, plus asynchronous reset assertion and pixel-domain synchronized release.
The parameter checks a declared configuration; it cannot detect a stopped or
misconfigured PLL. No PLL, constraint or clock group is added here.

Counters/render coordinates change on the rising edge. `render_active`, x/y
and `frame_start` describe the current pixel; x/y are zero outside active video.
The caller supplies combinational RGB for those coordinates. RGB, DE, HS and
VS are captured together on the falling edge for the subsequent APF pixel
capture. This half-cycle path needs ordinary physical setup/hold analysis in
the eventual top. A registered glyph/memory renderer must account for its
latency explicitly; it cannot be connected as if it were combinational.
Reset immediately clears all output registers and restarts a complete frame.
If the clock stops, the complete output word holds until reset; clock-loss
recovery and scaler behavior are not qualified.

`tools/test_companion_diagnostic_raster.py` checks every output word over two
complete frames: 153600 pixels, 1024 HS pulses and two VS pulses. Unique
coordinate-derived RGB checks pixel/control alignment, first/last active
pixels and all blanking. It also checks mid-active reset/restart, unconfigured
and wrong-frequency declarations, stopped-clock hold and reset while stopped.
`--sync-negative` changes HS to clock 2 and must fail the VS-to-HS guard.
The initial fixture failed because its initialized-low reset supplied no reset
edge before the first clock; the fixture now explicitly asserts reset.
Original fixture/log are preserved and hashed in the normal result.

Evidence is in `research/companion/diagnostic-target/raster-results.json` and
`raster-negative-results.json`; generated RTL/fixture/logs remain in their
separate `build/companion-diagnostic-raster-*` directories. Original template
and reference hashes are recorded without copying or modifying inherited IP.
This is binary ideal-clock simulation, not physical timing, APF scaler or
Pocket evidence. Text/status/input publication, registered glyph latency,
source/clock/constraint manifest and complete top integration remain next.
