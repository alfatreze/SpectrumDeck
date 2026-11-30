# V12 audio and inactive-pin binding review

15 October 2026. Source integration and existing mapped clock evidence only. No Quartus job, frozen input change, constraint adoption or deployment.

The reviewer verifies all 57 frozen V12 inputs and the existing map/clock report hashes. It binds the previously tested safe-pin module into the actual exported core and then through the configured APF top: all 65 output/inout port groups retain their identity connections. None is also referenced by the core body. This strengthens the prior component-only source proof; it does not replace fitted pad fan-in, output-enable, initialization or electrical review. A wrong PSRAM write-enable binding is rejected by an in-memory negative check.

The configured audio path is:

| Port | Source in V12 | Required follow-up |
|---|---|---|
| `scal_audmclk` | Pixel PLL phase0 output forwarded as audio MCLK | Realized frequency, pin waveform and receiver timing |
| `scal_audlrck` | Bit7 of an eight-bit counter clocked by that pixel output | Divide256 waveform, reset/start behavior and fitted pin timing |
| `scal_auddac` | Constant zero | Fitted constant fan-in, OE and physical safe-level confirmation |

All eight actual mapped audio counter registers use the phase0 pixel clock; no supervisor clock reaches this counter. Moving a counter clock to the CPU domain is rejected by the reviewer. The prior hash-bound silence simulation checks four full divide256 frames, zero data and reset. It uses an ideal test clock and does not qualify absolute frequency. Because every serial payload bit is zero, it also cannot prove nonzero-payload channel/bit alignment; this target only promises silence.

The previous I/O inventory conservatively called all three audio ports active. DAC is now refined to a source-constant output. The exact same 218 missing-delay entries remain: **191 source-constant/high-impedance entries and 27 active entries** (8 SPI/PAD, 17 video/DDIO, 2 audio clocks). Prior inventories remain preserved. No delay gap has been suppressed and no static exclusion has been emitted. This refinement applies only to the isolated diagnostic; it says nothing about the full Spectrum core's active audio or external memory interfaces.

## Absolute audio frequency remains a gate

[Analogue's audio requirements](https://www.analogue.co/developer/docs/openfpga/bus-communication#audio) specify 48 kHz audio with 12.288 MHz MCLK, 256 master clocks per stereo frame, and a System FPGA reconstructed serial clock. Silent data does not waive the clock requirements.

For the nominal 74.25 MHz input and the pre-fit clock report's virtual ratio4153/(512×49), the arithmetic gives MCLK12,291,145.169 Hz and LRCK48,012.286 Hz: approximately+255.955 ppm relative to the requested frequencies. These are model calculations, not measured device frequencies or confirmed physical PLL counter values. The requested IP frequency remains12.288 MHz; no IP edits were made. The pre-fit representation discrepancy was already documented in the DDIO/PLL review and remains unresolved here. Inspect realized PLL configuration and fitted clocks, then measure where needed; do not invent an accepted audio tolerance or label this discrepancy a confirmed silicon defect.

The 14 MHz CPU change does not affect these audio clock connections or divide256 behavior. The review therefore leaves the SPI host contract, external receiver timing, realized PLL frequency and physical pad/OE checks open. It makes no claim of audio, electrical or Pocket qualification.

Evidence: `research/companion/diagnostic-target/audio-safe-pins-v12-results.json`; offline reviewer `tools/review_diagnostic_v12_audio_pins.py`. Source/clock binding and both negative checks pass. The timer remains paused.
