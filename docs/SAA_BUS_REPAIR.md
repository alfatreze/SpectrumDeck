# SAA1099 bus timing repair

10 October 2026. Register-interface equivalence passes in simulation; the combined source is queued for synthesis after the video/RAM revision. Fitted timing and actual Pocket audio behavior remain open.

## Why the legacy exception needs replacement

The strict comparison on the earlier fitted candidate exposes a −2.295 ns setup path from the CPU address bus into SAA1099 register decode. SAA register selection, write-edge detection and register updates execute on every `clk_aud` edge, outside the `ce` guard used by the audio generators. The broad two-cycle destination exception therefore does not describe the write interface's capture behavior.

Removed its setup-2/hold-1 pair from `core_constraints.sdc`. There are now 36 remaining multicycle constraint lines requiring separate review; this change does not qualify those constraints.

## Registered transaction and reset

`core/saa_bus_port.sv` captures chip select, address/data selection, active-low write, eight data bits and reset together on `clk_aud`. The existing SAA instance receives that complete tuple one audio edge later. CPU, machine clock, audio enable and generator implementation remain unchanged.

Reset travels with the tuple. Forcing the staged write signal idle during reset would create a new falling edge when a write remains asserted after reset release. Capturing the write history and reset together preserves the existing receiver's discard behavior and prevents that replay.

The source and audio clocks are related PLL clocks. Capture and local receiver paths use ordinary setup/hold analysis. This is a timing pipeline, not an asynchronous synchronizer; it depends on valid generated-clock constraints and passing physical timing. The added delay is one audio edge (approximately 17.86 ns at 56 MHz), including reset at the SAA instance.

## Verification

The test extracts the actual SAA register declarations and sequential write/decode block from `saa1099.sv`, rather than maintaining a second implementation. Original and staged interfaces receive the same input trace; all 173 bits of register state and the write pulse are compared with the intended one-edge delay.

Three relative clock phases (3, 5 and 9 ns in a 2:1 clock model) each pass 321 selected writes and 2,192 checked audio-edge traces. Coverage includes every register selector, varying write duration, deselected writes, repeated reset and a selected write held low across reset. The final reset check requires the entire register state to remain zero, independently of the equivalence comparison. All other mailbox/reset/controller/download/video fixtures also pass: ten fixture types, twelve executions including phase variants.

These checks exclude the audio generators and analog output. They do not establish complete waveform equivalence, actual CPU peripheral transactions in every mode, metastability margins, physical timing or Pocket behavior. Short pulses that the original audio-edge receiver could miss remain outside a guaranteed delivery contract.

The TimeQuest audit requires SAA capture and receiver endpoints to exist and reports setup/hold into both. Inspect source-to-capture and local receiver paths after synthesis; positive post-map estimates are not timing closure. The next fitted candidate must pass all required corners under reviewed constraints, followed by audio/gameplay regression on Pocket.

Source identity, test output and the immutable VM job are archived under `research/baseline-repair/saa-bus-repair/`. The job performs synthesis and post-map validation only. No fit, assembly or deployment is queued by this repair.
