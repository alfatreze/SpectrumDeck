# Diagnostic APF command domain and SPI first consumption

14 October 2026. V9 source/native and mapped-clock candidate; map and clock audit completed after the VM resource gate cleared. No physical timing or card qualification.

## Correct an actual raw recapture

The V8 residual setup path from bridge_release to the APF command mailbox enable exposed an interface-domain mismatch. `companion_transport_control.sv` already crosses the tagged command through `command_link` into bridge_clk. Its `bridge_packet` and `bridge_strobe` are bridge-domain outputs. The diagnostic top nevertheless connected the APF adapter's `i_clk_sync/supervisor_reset_n` to pico/sr. That adapter's internal `bridge_mailboxes.transfer.command_box` consequently sampled raw bridge-domain packet/strobe in the supervisor domain, then crossed them back to the bridge. The tagged crossing upstream did not protect that extra recapture. Held levels and ideal simulation did not establish source-capture setup/hold safety.

V9 changes the isolated diagnostic binding to clk_74a/br. The APF adapter now captures the already-bridged packet in its actual source domain. Its internal mailbox remains present, with both ends in bridge_clk, preserving command acceptance and ticket/receipt logic. Production APF/core_bridge_cmd and guest sources are untouched. V8 and its timing evidence remain preserved; no timing exception is used to conceal the old recapture.

The actual APF/core fixture passes command acceptance/read48, guarded copy, stale receipt rejection, release/drain, occupied Reset Enter cancellation and terminal occupied clock fault. The stale-receipt mutant still fails. The frozen V9 full native firmware/Pico/APF/catalog/title replay passes41 commands,2720090 CPU cycles,672-byte observed stack and90875-cycle maximum observed loop interval. All230400 pixels and three status frames match the prior goldens. This finite native fixture uses emulated host/PAD and ideal PLL models; it does not exercise the physical serial bus.

Before adopting any mailbox timing proposal, rebind every V9 mailbox clock. The APF internal command mailbox should now be synchronous to bridge_clk and must **not** inherit V8's asynchronous first-stage exclusions or held-bundle exception merely because the instance name is unchanged. Keep that synchronous group ordinary unless its own measured paths justify another treatment. Other true asynchronous command/result/display/pad crossings retain their separate protocol contracts.

## Original SPI logic exercised over the pins

`prepare_apf_bridge_sim.py` only separates the original three bidirectional reg declarations into wire pins plus procedural driver registers and moves receiver declarations before use. An exact inverse comparison proves the original APF source text is recoverable; no FSM, sampling, buffering or timing action changes. The simulator fixture drives an explicit select assertion edge to reset the actual receiver. No receiver FSM, byte index, synchronizer or acquired address is seeded.

The tests use the original `io_bridge_peripheral.v` and actual `synch_3` implementation. They check84 writes and42 reads,840 bytes consumed by the actual address/write parser, three ideal serial periods42/70/126ns against a14ns bridge clock, and seven launch offsets. The diagnostic's big-endian mode is used. An independent scoreboard checks emitted address/data/strobe counts and the two-wire transmitted read words. A modeled response changes12 bridge cycles after each read strobe; the current read returns the prior buffered response, and the following read returns the update. This exercises the documented buffered read behavior without assuming immediate memory response.

The actual FSM consumes a received byte only after the byte-done synchronizer/edge detector and two additional trigger registers. Minimum observed source-byte assignment→parser consumption is72ns, over five modeled bridge periods. The parser uses rx_byte_2; its relevant rx_byte_1 sample is two bridge periods before consumption. Thus early unconditional samples can be irrelevant, while the last relevant sample must be correct. The source predicate argument gives at least three destination periods before that relevant first-stage sample; the finite test minimum is44ns. Any proposed data-route bound must retain setup/clock-skew/uncertainty margin against this deadline, not assume the first asynchronous sample is safe.

For the same84-write/42-read workload,1008 early rx_byte_1 samples are forced unknown and the independent results still pass. Late corruption of the sample propagated into the parser causes the expected wrong/missing-write failure. This is causal finite simulation, not an analog metastability model or an exhaustive clock-phase proof. It does not authorize false-pathing the whole SPI data cone.

The serial periods are explicit test inputs, not measured System FPGA clock limits. The source comment about one word per88 bridge cycles does not establish every intraframe edge or pulse width. Real receive clock/data timing, byte-done pulse width and stability through the last relevant sample remain external contracts. Bidirectional transmit/receive clock modes and physical pin/output-enable timing still need review.

Initial declaration-order, absent initial select-edge and observer state-value fixture failures are retained under build/companion-real-bridge-*-failure. Only simulator declarations and host/observer setup changed to recover them; original APF logic was not repaired to make the test pass.

## Reset-release scope

The actual reset_release module passes32 joint-reset phase cases and stopped-clock tests for both local domains. Assertion clears both outputs asynchronously; release requires exactly three local positive edges, including after a stopped clock resumes. Bypassing the synchronizer fails the edge-count observer. This qualifies finite digital behavior, not metastability reliability or fitted recovery/removal.

Only the asynchronous clrn pins of the intended cpu_release/pixel_release synchronizer registers are candidates for narrowly scoped asynchronous recovery/removal treatment. Downstream reset consumers, normal data/enable paths and unrelated resets remain timed. The corrected APF command binding must be mapped before judging its old reset-to-enable path; source reset naming alone cannot justify excluding it. No reset or SPI timing exception is adopted here.

## Evidence and launch state

Evidence under research/companion/diagnostic-target: project-export-v9-results.json, bridge-domain-native-results.json, physical-startup-results.json, physical-startup-negative-results.json, real-bridge-test/early-poison/late-negative-results.json, reset-release-test/negative-results.json and bridge-domain-map-launch.json. Source/generated/log hashes bind each fixture. V8 physical-core evidence is preserved separately.

V9's57 input files and archive were verified in `/tmp/spectrumdeck-diagnostic-bridge-domain-v9-20261014.gwFVCcOV`. No Quartus worker was started. The no-active-fitter guard found unrelated quartus_fit PIDs1004543/1004544, which remain untouched. An attempted SCP with an unresolved destination was automatically rejected before execution; a new explicit staging directory was then obtained and verified before the successful upload. This did not bypass the launch guard.

Next: after the resource gate clears, map V9 and verify APF command source clocks/ordinary paths and all startup/RAM clocks. Reconcile/reset/SPI/active I/O/DDIO and firmware budgets before selecting fit. The prior V8 map/strict analysis reference is389.27s; this is not a measured V9 result. No fit, assembly, card copy or automation recreation is authorized by a passing simulation alone.

## Completed V9 mapping

V9 map/strict analysis completed in424.91s; the separate clock trace completed in62.73s. All57inputs,14mapreports and5clockreports are hash-verified in build/diagnostic-map-v9-retrieved; archive SHA256800cbad57e6b7c56e652dbb9b62519f801f181b08bcb75e865eac3450e9f96f4. All407internal command-mailbox registers now use clk_74a. Comparing all13866logical register names with V8 finds exactly203clock changes:202mailbox source registers plus the adjacent submitted flag. All other clock assignments are unchanged, with no added/removed logical registers. The29startup registers remain clocked by clk_74a. The initial comparison guard rejected the adjacent submitted flag; source review confirmed it shares supervisor_clk in bridge_mailboxes, and the reviewer scope was corrected without an RTL change.

Resources remain12936registers/274432memory bits/1DSP/2PLLs/nineRAMrows. DefaultSlow85 strict unplaced setup/hold/recovery/removal remain−14.887/−30.470/+1.279/−4.032ns. Those global numbers remain dominated by unresolved crossing/reset classifications and do not measure closure of the corrected group. No timing exception has been adopted. Coverage has no missing/multiple clocks;4input and214output delay gaps remain. Next reconstruct exact crossing scopes for V9 while keeping the now-synchronous internal APF command group ordinary, then finish RAM-pin/SPI/reset/DDIO/I/O and firmware-budget contracts before physical fit selection. No fit/assembly/card deployment occurred.
