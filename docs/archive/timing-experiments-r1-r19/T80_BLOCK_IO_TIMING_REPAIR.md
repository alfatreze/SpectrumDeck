# T80 block-I/O sum experiment

The A2 physical CPU path runs from F[6] through microcode, RegAddrA and the
register mux, then two carry chains to F[0]. The source block-I/O flag update
adds DI_Reg to the low byte of ID16 (RegBusA incremented or decremented).
This experiment targets that serial arithmetic. Exact netlist attribution and
improvement remain subject to a fresh map and all-consumer review.

The isolated transformation in tools/prepare_t80_block_io.py precomputes
nine-bit DI_Reg+1 and DI_Reg-1, adds the selected register byte in parallel,
and selects direction after those sums. Incrementing FF or decrementing 00
wraps the original eight-bit operand; toggling bit eight corrects that case.
For defined binary inputs the result is exactly
`DI + ((register +/- 1) modulo 256)` in nine bits. Equal sums preserve carry,
half-carry and the subsequent low-three-bit XOR/parity calculation.

Only the one block-I/O expression changes. ID16 remains intact for every
other consumer. There are no new registers, clock/reset changes, pipeline
stages, assignment-priority changes or timing exceptions. The baseline is the
frozen audio-r2 CPU, including its existing displacement helper; production
CPU and frozen references remain unchanged.

The proof runner retains fresh source copies, generated fixtures, hashes and
logs. It compares all 212 visible register bits, address, write data and eight
bus controls on each released-reset edge. The instruction fixture includes
INI/IND/INIR/INDR/OUTI/OUTD/OTIR/OTDR, byte-boundary operands, modeled port
data, pause, WAIT, BUSRQ, DIRSet and repeated three-edge reset release. An
internal observer requires actual flag-capture coverage for all eight opcodes.
This is finite ideal binary simulation, not all opcodes/modes, arbitrary
unknown/weak std_logic values, full memory/media, physical timing or Pocket
qualification. The separate arithmetic/peripheral traces and 256 IM2 reset/restore/WAIT
epochs also pass. Further combined-consumer mapped review remains required
before promotion. A mutant omitting increment-wrap correction must fail.

No candidate is selected on arithmetic equivalence alone. Follow with actual
CPU regressions and strict mapped endpoint/resource/clock comparisons; preserve
FDC, RAM inference and all ordinary paths. The combined fit remains gated by
the full-core timing repair plan.

Strict map launched after the simulation checks and source/hash verification.
Candidate and launch identity are recorded in
research/companion/diagnostic-target/native-cpu-block-io-r1-map-launch.json.
Measured reference maps took 15m39–17m37 plus audits. No fit is queued.
Map acceptance must check all four corners, CPU and GS consumer groups,
register/RAM clocks, inferred memory and routing/resource cost. Parallel
candidate sums may cost more logic; no area or timing improvement is assumed.

## Result: preserve experiment, do not select

The map and all-corner consumer audits completed. The targeted F6→F0 setup
improved from −5.970 to −5.374 ns at Slow0 and −5.041 to −4.405 ns at
Slow85. Both remain negative. Main PC, WZ, IncDecZ, register-file and GS
worst setup paths worsened; the flags group also worsened at fast corners.
The experiment is therefore not promoted over audio-r2. No additional
arithmetic-only variant is justified by these results. Investigate the actual
microcode/register-selection fan-in and its capture predicates next.

All 224 inputs and 306 archived evidence files verified. Memory bits/DSPs/PLLs
remain 1314656/14/2; all 926 actual RAM clock pins and all 19363 common logical
register clocks retain ownership. One stepping-rate logical representative is
absent with unchanged FDC source. PAD parameters match by register name; atom
IDs and report order are not stable identifiers. No new constraints were added.
Machine-readable evidence: native-cpu-block-io-r1-map-review.json under
research/companion/diagnostic-target. These are unplaced estimates, not
physical closure. No fit, assembly or deployment was launched.

## Next investigation: operand provenance rather than arithmetic

At block input flag capture (I_BTR, TState1, IR0=0), the observed original
operand comes from the registered RegAddrA_r selector. At block output capture
(I_BTR, TState2, IR0=1), its selector is Alternate&10 for XY_State00 or
XY_State1&11 otherwise. The packed DOR register image exposes the same selected
16-bit word. At these captures, IncDec_16(3) equals IR(3). These are relationships
to test at actual captures, not permission to reroute every RegBusA consumer.

An observation-only paired CPU test retains the original arithmetic and all
output behavior. It checks the selector, full word and ID16 result, rather than
assuming that an instruction-name description gives the operand. A deliberately
wrong registered source must fail. See tools/test_t80_block_source.py. A future
isolated routing change still needs alternate/indexed/restore/WAIT/IRQ/mode
coverage, all-consumer comparison and mapping; no routing change is adopted by
this observation. The global IR-to-IncDecZ path remains a separate target.

The observation passed 317 original block captures and 269 captures with EXX and
DD/FD-before-ED sequences, including 135 alternate-bank captures. The wrong
source negative fails at 805 ns. Indexed captures remain zero in the prefixed
fixture, so a nonzero XY_State capture relationship is not qualified by this
test. Source/generated/tool hashes and exact fixtures are retained in
t80-block-source-results.json under research/companion/diagnostic-target.
