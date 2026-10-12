# PSG source-clock read return

12 October 2026. Experimental candidate completed map and is undergoing read-only endpoint/clock audits; no production change,
fit, assembly or hardware qualification.

The physical read failure is YM2149 address/data at56MHz→T80DI_Reg at112MHz,
with only8.928ns before the first fast capture. Register the PSG read byte
inside JT12 on its existing56MHz clock. The decode then has a full source
period before a short registered byte crosses to the existing CPU input latch.
FM status keeps its original direct path. Optional PSG_READ_PIPELINE defaults
to0 in JT12/JT03/Turbosound; the experimental main core opts into1. Guest
clocks, enables, reset release, instruction/vector bus, firmware and constraints
remain unchanged. A112MHz first-capture register alone would retain the old
failing first-capture relationship.

The fixture runs two copies of the actual split-bus T80 in GHDL against two
copies of full Turbosound/JT03/JT12/YM2149 in Verilator. The candidate copy adds
only the optional read register. A text bridge supplies stable pre-edge read
data to both CPUs, then advances the sound edge after CPU sampling, preserving
ideal simultaneous-edge old-value semantics. Both56MHz alignments are tested
against the fast clock. Models compare visible registers, addresses, write
data and M1/MREQ/IORQ/RD/WR controls on every active CPU edge.

Each final reset case passes16001edges,109selected reads and108PSG data writes.
Read/write masks cover all16registers on both chips. Stimulus includes repeated
reset, synthetic WAIT/pause/restore and the source core's reset-on0066 fetch
predicate. This exercises that reset behavior, not complete NMI entry or every
snapshot state. A deliberately staleFFreturn fails at the selected CPU read,
confirming that the fixture observes the experimental output. Register14/15
use the inherited unconnected port inputs as modeled by Verilator; dynamic
GPIO and FM status/timers are not qualified. The defaultFMbypass is structurally
unchanged. Clock ratios and phases are ideal; no analog/gate-delay proof follows.

All original source hashes match the frozen instruction-bus candidate.
Generated CPU wrappers expose a passive capture marker; the CPU logic remains
actual RTL. Simulation copies give the legacy divider an unused default3
because Verilator rejects its required non-ANSI parameter; every tested
instance explicitly overrides num_ch. This compatibility edit is absent from
the map candidate. Original GPL/permissive headers are retained; inherited RTL
is not relicensed as MIT. Evidence is research/companion/psg-read-return/
functional-review.json and full build/psg-read-proof-retrieved.

The failed GHDL export option, legacy parameter and spaced Make-directory
attempts are preserved. The working fixture uses live GHDL/Verilator simulation
and a space-free temporary build directory. The final bridge has a180second
deadline per case and terminates only its own child processes on expiry.

Immutable204-input map candidate changes exactly four files from the reviewed
base: main opts in, Turbosound/JT03 forward the option, and JT12 registers the
PSG return byte. Probe labels are removed; divider, firmware, constraints,
APF and every other input remain byte-identical. Map/post-map estimate15–25min
was reported before worker910523 started10:53:17UTC in
/tmp/spectrumdeck-psg-read-return-map-20261012.1xsaobpj.25140MiBfree and no other
map/fit/STA job at launch; archive/all204hashes verified.

Next verify mapped frequencies, exact return-register clock ownership,
source decode→return full-cycle setup/hold and return→CPU ordinary capture
paths, bothPSGs and retained FM/CPU/GS/OSD/APF clocks and memory. The generic
clock gate alone is insufficient. Inspect address→DI_Reg, DI_Reg→CPU and
u765state→hds separately; those earlier physical failures remain gates. No
further fit until map review and a measured estimate; no assembly/deployment
until effective constraints, physical corners, coverage and safety pass.
