# Original PAD serial-pin proof

15 October 2026. Finite digital simulation of the original APF receiver, not a physical interface qualification.

`test_native_pad_serial.py` compiles original `io_pad_controller.v`, original `synch_3`, and the diagnostic typed-word mailbox. A reversible simulator adapter separates the original `inout reg` into a wire pin and procedural driver, and moves existing declarations before use. An exact inverse comparison rejects any additional logic change. Production APF sources remain untouched.

The host reads commands from the actual one-wire pin, sampling all 32 bits independently. It recognizes the native `4A10000C` poll and `4AFE0000` heartbeat, then responds with two complete 12-word controller reports using explicit 60-parent-cycle symbols. Independent checks verify every player's 32-bit key/type word, joystick word and low-16 trigger field. Player-one's complete key word passes through the actual diagnostic mailbox to the supervisor clock. Four native commands, two reports and 26 field/mailbox checks pass.

Warm reset retains the APF-published key, as the original source specifies. The jointly reset downstream mailbox then republishes that coherent held key. Firmware's separately tested neutral-rearm policy remains necessary: a held key is not a fresh press. Withholding the subsequent poll reply raises the original receiver timeout. The test observes that timeout; it does not claim a later successful report after timeout recovery.

The simulator explicitly initializes only the three free-running timeout/poll/heartbeat counters to zero. No protocol FSM, received word, byte index or input synchronizer acquisition state is seeded. This assumption is visible in the fixture and must be reconciled with FPGA power-up initialization; the result is not an uninitialized four-state cold-start proof. Resetting the receiver alone does not initialize all of these counters.

Removing the type nibble from the simulated receiver's published key fails the independent oracle with `got00000010 expected10000010`. The original receiver logic was not repaired to make the positive test pass.

Bridge and supervisor clocks are ideal 14ns/142ns; host symbols use one explicit phase and width. Real host pulse-width tolerance, all relative phases, metastability, pin/output-enable turnaround, fitted input timing and Pocket behavior remain outside this proof. No PAD false path or I/O delay is adopted. This advances the native receiver prerequisite while retaining the external timing gate.

Evidence: `native-pad-serial-results.json` and `native-pad-type-negative-results.json` under `research/companion/diagnostic-target`; original/generated source and logs are hash-bound. Raw simulations are `build/native-pad-serial-test` and `build/native-pad-serial-type-negative`.

## Mapped initialization audit

A subsequent read-only atom query found86named counter/key FFs:21timeout,15auto-poll,18heartbeat and32player-one key bits. Their counts match the mapped clock inventory. Every FF reports BOOL_POWERS_UP=0 **and BOOL_POWER_UP_DONT_CARE=1**. The zero-valued field therefore does not establish guaranteed retained initialization. The pin proof remains conditional on its explicit counter-zero model; this finding is not evidence that a Pocket has failed. Next exercise alternative initial counter/key values and review first-valid-input admission without silently assuming a boot delay initializes the receiver. Evidence: v9-pad-powerup-review.json. Original APF and frozen inputs are unchanged.

## Alternative startup models and V10 candidate

Three additional finite binary startup models vary the timeout/poll/heartbeat counters and initial published key. All complete the same two-report/warm-reset/timeout workload. They also demonstrate that an initial nonzero or valid-neutral key can reach the supervisor before a real controller report: CDC coherence alone does not establish report validity. No acquired protocol state is seeded.

V10 is a separate diagnostic export with only four QSF POWER_UP_LEVEL LOW instance assignments, for the three counter fields and player-one key. Installed CLI assignment information documents this option; the similarly named POWER_UP_DONT_CARE is not a legal assignment. Original APF RTL, all V9 inputs and timing SDC remain intact. Mapping is running to check actual assignment scopes/retained startup attributes and clock/resource effects; acceptance is not assumed. The GUI-only package discovery failure and a broad CDB enumeration internal error are preserved. Evidence: native-pad-startup-model-results.json and pad-powerup-map-v10-launch.json.

## V10 target rejection and V11 correction

V10 completed mapping but failed startup qualification: Quartus QSF parsing retained the literal braces around all four target names and ignored those assignments. All86mapped counter/key FFs remained dont-care. Both failed source and reports are preserved. V11 changes only target quoting to double quotes. A pre-map project API guard reads back exactly the four intended names with Low values and verifies all57input hashes. V11 mapping is running; parser success is not proof that synthesis bound the assignments. Inspect actual startup attributes and ignored-scope warnings before acceptance.

## V11 mapped startup qualification — 15 October

V11 map and clock audits completed. All86selected counter/key FFs retain LOW initialization: BOOL_POWERS_UP=0 and BOOL_POWER_UP_DONT_CARE=0. There are no ignored POWER_UP assignment warnings. The21timeout,15auto-poll,18heartbeat and32key FF counts match the mapped inventory. All13,866logical register clock assignments, resource totals and nine RAM rows match V9. Only QSF differs; APF RTL, timing SDC and firmware remain unchanged.

This qualifies retention in the mapped netlist, not actual configuration behavior, fitted reset release or physical PAD timing. Warm reset continues to retain the published key. V10 remains preserved as a rejected assignment-scope experiment. Evidence: `pad-powerup-map-v11-review.json` and `map-review-v11.json`; archive SHA256 `c0a683ad6eb82425461fa39903a359a862be90f61d21af1b729da61f922c56fe`,88files/57inputs. No fit, assembly or Pocket test occurred.

## Next report after no-response timeout — 15 October

The isolated `test_native_pad_timeout_recovery.py` extends the preserved serial fixture through a missing reply, native timeout, and a subsequent complete12-word report without a reset or acquisition-state seed during recovery. It checks the old key remains held during the timeout and that all player fields plus the typed mailbox match the next report. The recovered player-one key is distinct (`10000030`, following `10000020`). Three reports/39field-and-mailbox checks/five commands/one timeout pass. The original two-report fixture and source remain unchanged.

The first extension reused the original Boolean frame selector, so its third key equaled the second key although other fields differed. That passing fixture/tool/result is preserved in `build/native-pad-timeout-recovery`; the final distinct-key profile is `build/native-pad-timeout-recovery-distinct`. This refinement strengthens the mailbox freshness observer. It is not an RTL repair. Counter-zero startup and ideal symbol/clock assumptions remain explicit. Partial-response timeout, real-host pulse bounds, physical I/O and Pocket behavior remain unqualified.

Omitting the native timeout branch's `state <= ST_RESET` in a generated negative copy fails the bounded next-report observer with `post-timeout report not acquired`. Positive and negative source/generated/log hashes are in `native-pad-timeout-recovery-results.json` and `native-pad-timeout-recovery-negative-results.json`. No timing exception was introduced.
