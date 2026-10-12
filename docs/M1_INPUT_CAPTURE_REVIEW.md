# M1 input capture hypothesis

12 October2026. Simulation experiment only; no candidate source or timing exception adopted.

The split instruction/vector bus already feeds T80 DInst independently. The wrapper still captures its ordinary DI_Reg during MCycle1/TState3, including young address values. Suppressing only MCycle1 captures is a possible way to isolate ordinary memory/I/O input timing. It must not change fetch/vector data or ordinary DI_Reg timing/reset.

The isolated test copies the six actual frozen PSG-candidate T80 sources, changes only the comparison wrapper's input-capture predicate to exclude MCycle1, and enables its existing InstructionBus option. Golden comparisons use the legacy-compatible default wrapper. Port reads compare39770edges/600read samples; arithmetic compares39770edges; IM2 compares28860edges/256reset/restore sequences. Visible212-bitCPUregisters, bus address, write data and eight checked buscontrols match. Synthetic WAIT/pause/BUSRQ/restore and repeatedreset are included. Deliberately replacing ordinary captured data withzero gives an expected visible-state/bus counterexample. All source/generated hashes verified. Missing defaultGHDL path failure preserved; use existing project-local runtime, no package installation.

These fixtures do not cover every opcode, indexed/interrupt/NMI sequence, mode or legal snapshot state. Source T80 consumers of ordinary DI include address/PC/WZ, flags, BusA/BusB and data-bus selection. The complete M1 data-use boundary is not proved merely because these fixtures pass. Reset/restore priority and later consumption of a previous input value require explicit review. No blanket address multicycle is justified by this result.

Next record actual non-M1 capture address ages and skipped youngM1 events in the same golden comparison. Then classify every DI consumer under its actual capture/selection predicate, expand opcode/vector/NMI/reset/restore coverage and test intentional stale/premature data. DI_Reg→WZ is a separate first-consumption timing contract; suppressing M1 does not prove a two-cycle ordinary output handoff. Only after those proofs can an optional wrapper change or narrow data-only constraint enter an immutable map candidate. No new fit/assembly/deployment.

## Capture-age counterexample

The extended port fixture with actual wrapper age observer fails at351665ns: an ordinary(non-M1) captured address is younger than19ns. The earlier arithmetic-only observer's2141ordinary stablecaptures did not cover this state. This invalidates promotion of the non-M1 classification to an unrestricted two-cycle address pair. The hypothesis preserves visiblebehavior in the goldenfixtures but does not yet establish timingeligibility. Preserve both results.

Source T80 assigns A from DIR(79:64) in the DIRSet branch outside the normal ClkEn branch, while wrapperDI_Reg capture has noDIRSet exclusion. The first post-restore/control capture must be classified with the actual integrated snapshot/enable contract. Do not alter restored write-data/cadence or mask this failure with a blanket exception. Diagnostic observer records age/MCycle/TState/DIRSet/WAIT/address; it changes no logic.

Detailed counterexample:351665ns, Aage10ns,MCycle2,TState3,DIRSet0,WAIT1,A0000. This is an actual ordinary capture, not a skippedM1 event. CurrentDIRSet is deasserted; diagnose previousrestore/reset/enable history before attributing the cause. Source restore bypass is a lead, not established rootcause. No hypothesis adopted.

## History identifies the restore producer

Passive trace confirms previous351655ns DIRSet1/P1/N1/POL0/MCycle2/TState3/AFFFF. T80 restores A0000 outside ClkEn; next351665ns DIRSet0/POL1 captures that ten-nanosecond-old address. The synthetic one-edge restore is the demonstrated cause of this counterexample.

Frozen core/snapshot-loader hashes verified: loader asserts REGSet after download, keeps it while combined CPU reset is active, and decrements hold3 only after cpu_reset_ready; this retains four receiving restore edges. Snapshot reset is included in CPU reset and the reset-release pipeline is three edges. The source contract is stronger than arbitrary one-edge midcycle DIRSet stress. A separate qualified-window model is being tested against the same actual CPUs, with the counterexample preserved. This model is not full Verilog-loader/VHDL-CPU co-simulation or a proof of every warm/reset/clock/pause ordering. Ordinary restore data timing remains separately constrained.

## Held restore-window model

The separate modeled ready/hold3 sequence passes actualCPUgolden comparisons39770edges/1065port-read samples. All1857observed non-M1 capture address ages are at least19ns;1656M1 captures omitted, including1581young addresses. Random CEN/WAIT/BUSRQ controls remain, restore is held through modeledreset and four receivingedges instead of arbitrarymidcyclepulses. This is conditional support for the ordinary capture contract, not permission to ignore the preserved one-edge restore failure or classify all warm/APF/snapshot transitions as safe. Replay productionloader vectors with guest enables running and every relevant release/hold phase before any constraint adoption.

An additional actual T80 observer measures DI age at direct LDZ/LDW TState3 WZ captures. This is independent of address producer age: a return byte can be captured with a mature address and still be consumed by WZ at the immediately following fast edge. No two-cycle DIReg→CPU exception follows from address-side evidence.

## Direct WZ data consumption is one fast edge

The initial port program lacked100directWZevents; that coverageguardfailure is preserved. A targeted ordinaryIN/alternatingJP program toggles highaddress bytes and exercises directLDZ/LDW loads. The initial60second timeout is retained; a bounded120second rerun passed, with owned-process timeout output now preserved.

Goldencomparison39770edges/3121port-read samples passes. ActualCPU observers record961directWZcaptures each;639/642 changed-data ages are below19ns, minimum10ns (one modeledfastperiod).1962ordinary addresscaptures allage>=19ns withthequalifiedrestoremodel;1732M1captures omitted including1694youngaddresses. No simulation delay or data-path timing was changed to obtain this result.

Consequently, the ordinaryDIReg→WZ path cannot be covered by a general two-cycle data exception. This remains a genuine one-edge designrequirement, independent of heldaddress/IR/MCycle contracts. Repair should shorten the actualdata cone/mux priority with behavior-preserving RTL/fitter evidence; isolate and test each WZ writer's priority before restructuring. Address-side proof may use a stronger validrestore contract, but requires actual integrated sequence coverage first. No CPU source or SDC change has been adopted and no map/fit/assembly launched.
