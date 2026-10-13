# Diagnostic PAD and inactive physical pins

13 October 2026. Source-level preparation for the companion-only target; no card build or physical qualification.

`tools/test_companion_real_pad.py` exercises the original APF `io_pad_controller` protocol FSM through a modeled open-drain serial host. The Icarus adapter only changes the inout procedural driver declaration and moves engine declarations before consumers. It verifies exact inverse reconstruction of the inherited source; production APF remains unchanged.

The fixture retains the full 1,048,576-cycle startup and receives the receiver's actual `4A10000C` poll request. Two returned 12-word packets exercise all four controllers' key, joystick and trigger fields. The first controller's complete 32-bit key/type word crosses the actual diagnostic PAD mailbox into an unequal-clock supervisor domain. The observer rejects torn or type-stripped snapshots. One heartbeat occurs; this is not a heartbeat timeout/recovery matrix. Removing the destination type bits fails the expected observer.

Five uninitialized free-running counter/queue values (`rx_timeout`, `auto_poll_cnt`, `heartbeat_cnt`, `auto_poll_queue`, `heartbeat_queue`) are explicitly seeded zero to model finite binary FPGA power-up. No protocol/engine FSM state, received controller data or mailbox payload is seeded. This does not establish mapped vendor power-up behavior or four-state cold-start correctness. Ideal clocks, pullup and one modeled serial rate do not qualify Pocket electrical behavior, short taps, stopped clocks, all controller types, native Pico input policy or the physical top.

`tools/prepare_companion_safe_pins.py` extracts static physical-pin assignments from the reviewed Analogue template. It retains template cartridge directions/reset behavior and releases unused link, RAM data, debug and RFU pins. Two explicit changes mask both SDRAM byte lanes (`dram_dqm=11`) while CKE is zero and release `aux_sda`. Inherited license terms are retained. The resulting component is not yet instantiated in a physical top.

`tools/test_companion_safe_pins.py` elaborates every output/inout against 65 explicit expectations, including write/output/chip-enable inactivity, stopped RAM clocks, released data buses and the template cartridge controls. Deliberately asserting `cram0_we_n` fails. These are static RTL value checks; actual top connectivity, mapped output enables, pin locations, board electrical behavior and configuration/startup behavior remain gates.

Evidence is in `research/companion/diagnostic-target/real-pad-results.json`, `real-pad-negative-results.json`, `safe-pins-preparation.json`, `safe-pins-results.json` and `safe-pins-negative-results.json`. Raw generated source, fixtures and logs remain under `build/companion-real-pad-test`, `build/companion-real-pad-negative`, `build/companion-safe-pins-test` and `build/companion-safe-pins-negative`.

Next bind real PAD and inactive pins in the isolated physical adapter, implement cold slot-table/runtime `008A` catalog metadata and firmware recovery, then close the source/IP/initializer/clock/reset/constraint manifest before map and physical qualification. Host-finished/no-late-write and occupied-reset contracts still require evidence. No map, fit, assembly or deployment was launched.
