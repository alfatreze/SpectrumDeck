# Joint CPU/FDC repair measurement candidate

The candidate derives from frozen audio-r2 and changes only T80.vhd and u765.sv.
It excludes both earlier rejected arithmetic-only/byte-predicate experiments.
The original APF, finite measurement firmware, PLL IP, pin assignments and SDC
remain byte-identical. The exerciser retains guest-launch permission low.

The CPU block-I/O sum uses a dedicated operand selector derived from the actual
capture-source observations: registered A selector for input and explicit
alternate/XY selection for output. Direction comes from the opcode. The same
16-bit increment/decrement arithmetic is retained; no new registers/captures.
The separate IncDecZ capture uses terminal comparisons to 0001/FFFF rather than
adding/subtracting and then reducing the entire result to zero. Other ID16
consumers, priorities, reset, restore and instruction/bus timing are unchanged.
Paired actual traces cover block I/O, EXX/prefix, arithmetic, ordinary port reads,
and 256 IM2 reset/restore/WAIT epochs. An exact extracted predicate oracle
exhausts all 131072 binary word/direction combinations. Wrong operand routing
fails the actual CPU observer. This is finite default-Z80 evidence, not every
opcode/mode/metavalue or complete GS/media/device qualification.

The FDC maintains byte, timeout and sector terminal predicates at all original
writers and an exact 17-bit shadow of the original weak-sector triple expression.
Both counts and predicates hold over reset and acquire correlation through the
actual load paths. Branch priority and earliest consumption are retained.
Separately kept blocking seek-sum temporaries are consumed in the same edge
process; mapping must confirm their actual synthesis and clocks rather than
assuming that an attribute enforces a particular implementation. Native read,
write, weak rotation, LBA rollover, timeout, zero length and reset/remount traces
pass against the original controller and independent payload/writeback oracles.
The exhaustive seeded count matrix and missing byte/timeout writer negatives
also pass. There is no new reset or functional CE delay.

Before a measurement fit, verify immutable manifests, mapped ROM words,
actual register/RAM clocks, memory inference, PAD startup settings, effective
constraints and all CPU/FDC consumer groups. The full-core measurement
classification in DIAGNOSTIC_FIT_GATE_CLASSIFICATION.md remains applicable:
known ordinary/CDC/reset/I/O failures are identified measurement targets and
must remain visible. A fit is not release, assembly or deployment authorization.
Missing external electrical bounds and product/native-launch workload remain
release gates. Never claim closure from mapped estimates or fit exit alone.

The user requested continuation through repair or fit start. No recurring timer
is restarted. Report measured runtime references and repeat no-active-Quartus
and >1GiB memory guards immediately before any fit. Latest comparable full fit
was 3h04m39; earlier references span 1h27m35–4h41m plus audits/placement variation.

The first combined map was preserved but rejected: its targeted CPU gains
(F6→F0 4.812ns and IncDecZ 3.793ns at Slow0) accompanied 0.845–1.002ns
regressions into WZ/register-file/PC consumers, exceeding the predefined
0.8ns comparison guard. All targeted FDC groups improved, with Slow0
count→state +1.406ns and timeout→seek +2.537ns.

The r2 candidate retains that FDC logic and computes ID16 using per-bit prefix
toggles: bit i toggles when all lower bits are one for increment or zero for
decrement. This removes the shared arithmetic carry chain without adding a
capture stage. An oracle instantiates the exact extracted expressions over all
131072 binary word/direction cases. Five actual paired CPU profiles pass, and
a deliberately unchanged bit0 fails at the CPU architecture/bus observer.
Unknown-valued numeric_std warnings remain in preserved logs; this is not a
proof of every std_logic metavalue or CPU mode. Fresh mapping must show whether
the change improves the complete consumer picture before any fit.

The r2 map passed the preset comparison and immutable-input gates. Slow0
F6→F0 improved from -5.970 to +0.126ns; count→state from -3.535 to
+1.908ns; timeout→seek from +0.354 to +2.162ns. WZ/register-file improve,
and the PC/GS regressions remain within the preset 0.8ns guard. The remaining
CPU decode, seek arithmetic, reset, audio/transport CDC and hold failures are
explicit in native-joint-r2-map-review.json. Physical measurement fit started
17 October 00:12:24 UTC, root recorded in native-joint-r2-fit-launch.json.
No physical closure, assembly or deployment is claimed.
