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
