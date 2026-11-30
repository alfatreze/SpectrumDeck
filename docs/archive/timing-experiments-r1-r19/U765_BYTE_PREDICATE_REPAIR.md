# Isolated FDC byte-count predicate experiment

The fitted A2 byte-count-to-state path fails setup. The experiment in
tools/prepare_u765_byte_predicate.py maintains a zero predicate alongside the
16-bit count at its three actual writers: command load, read consumption and
write consumption. The state branch reads that predicate at the same edge as
the original zero comparison. It preserves completion-before-timeout priority.

A typed 16-bit function preserves the existing size-code/DTL expression context.
On decrement, the next count is zero exactly when the old count equals one,
including modulo underflow from zero. There is no new reset assignment: the
original count and the new predicate both hold during reset and disabled edges.
They acquire their correlation at the first actual command load. The predicate
must not be treated as known before that load or seeded as a production default.

Paired actual controller tests pass 65536 size-code/DTL combinations through the
actual load assignment and all 65536 old-count values through read and write
consumption states, totaling 264291 checks. Comparisons include visible data,
SD requests/LBA, state, buffer controls, count, sector size, seek position and
timeout. Completion-versus-timeout priority, earliest next consumption,
disabled/reset hold and fresh load after reset pass. The transition matrix seeds
internal state and establishes the predicate/count relation consistently;
it is not a native image acquisition proof. Removing the read-consumption
predicate update fails the terminal-zero observer as expected.

Sources, generated fixtures, logs and hashes are preserved in
build/u765-byte-predicate-proof-a2 and build/u765-byte-predicate-negative-a2;
research/companion/diagnostic-target/u765-byte-predicate-results.json records
evidence and limits. Earlier a1 fixtures remain preserved. These are finite
binary Verilator checks, not unknown-state, APF, Pocket or physical timing tests.

Next qualify native read/write/weak-sector/LBA transitions, timeout/results
drain and reset/remount before mapping. Sector-size and timeout cones require
separate review. No production FDC source or constraints were changed and no
FDC map, fit or deployment was launched by this experiment.

## Native command and synthetic media proof

The final native profile passes 28 real port-command packets through the
unseeded scanner, table/count acquisition and actual dual-port buffer. The two
drives use finite standard 128/1024-byte images and extended three-version
weak sectors. Independent byte/writeback checks pass 5888 read bytes and 2304
written bytes, including buffer/LBA rollover. Sixty-two SD operations include
six writebacks. Timeout/result drain, zero DTL, weak rotation 0/1/2/0 and reset
while an SD read is outstanding followed by drain/remount/new command pass.
The predicate writer mutant fails the native observer. No state/count/table
acquisition is seeded; only untouched offset RAM is initially poisoned.

Six generated image snapshots are preserved and independently decoded for
header, sector/track extent and payload. Source/generated/image/tool hashes
and earlier failed fixtures are recorded in
research/companion/diagnostic-target/u765-byte-predicate-native-results.json.
A compiler enum-reference failure was confined to fixture syntax, recovered
using enum values parsed from the exact source. A static task-local counter
accumulated waits between calls and produced a false deadline; automatic task
lifetimes correct that fixture budget. No controller repair was made for either
failure. Raw final proof: build/u765-byte-predicate-native-a5 and
build/u765-byte-predicate-native-negative-a5.

This remains a finite single-cylinder/single-head synthetic-media test with an
ideal SD model and fixture CYCLES100. It does not qualify all images, protection,
weak policies, reset phases, real media, APF contention or device timing.

A strict map of the FDC-only delta over audio-r2 is now running. The rejected
CPU arithmetic experiment is excluded. Latest measured comparable map took
18m15 plus 5m21 audits; no fit is queued. Require whole FDC consumer/resource/
clock/RAM/PAD and all-four-corner review before selecting the change. Sector-size
and timeout logic remain unchanged and may still dominate. No production
FDC/CPU/SDC source or frozen reference was changed.

## Map result: preserve experiment, do not select

All source/report hashes and all four mapped corners were reviewed. The direct
predicate-to-state path has positive setup/hold (minimum 4.176/1.119 ns), and
count-to-state improves about 0.6 ns in slow corners, but count-to-state still
fails. Timeout-to-seek worsens from +0.354 to −1.914 ns at Slow0 and +0.852 to
−1.258 ns at Slow85. The new predicate inherits ordinary reset/control paths
with setup −4.667/−4.677 ns in the slow corners. These are not excluded.
The isolated change is therefore not promoted or selected for a fit.

Mapped resources remain 16594 registers, 1314656 memory bits, 14 DSP and 2 PLL.
All 29 RAM groups and 926 actual RAM clock pins retain their ownership. All
19363 common register clocks and all 87 PAD startup parameter records match.
The new predicate is on the actual FDC112MHz clock. One stepping-rate logical
representative is absent; this is not a missing memory clock. Effective SDC
still contains only the two inherited vendor FIFO exceptions.

Next inspect the combined timeout/priority/action-enable/seek cone and the
functional reset/control sources. The native test suite is retained for that
larger correction. A single positive terminal-flag path does not establish
whole-controller improvement. Machine evidence:
research/companion/diagnostic-target/native-fdc-byte-r1-map-review.json.
No build is active from this review and no fit, assembly or deployment ran.
