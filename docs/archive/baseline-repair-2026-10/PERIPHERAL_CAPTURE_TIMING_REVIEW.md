# Peripheral capture timing after the instruction-bus fit

12 October 2026. Physical reports are verified; no correction or new constraint
in this document is adopted.

The raw instruction/vector split did what it was intended to do: all48fitted
PSG→IR/WZ setup/hold reports are empty. It does not close ordinary guest reads.
At Slow85, YM2149addr[1]56MHz→main DI_Reg[2]112MHz has8.928ns relationship,
-.586ns skew and9.408ns data delay, failing-1.186ns. Address→DI_Reg fails
-2.475ns; the existing DI_Reg→CPUWZ handoff fails-.228ns. These are distinct
producer/capture contracts and must not share a blanket sound/CPU exception.

The actual wrapper input observer passes2141non-M1 captures with address age
atleast19ns in40001ideal10ns-clock edges.1586M1 captures include1043addresses
younger than19ns. Thus the earlier normal-address observation does not justify
a two-cycle exception on every DI_Reg capture. Whether M1 latched data is
unconsumed, or can be omitted safely, requires source/data-use review and
golden opcode/interrupt comparisons before changing capture logic. The
instruction/vector bus already uses its separate source; that alone is not a
proof about every other consumer of the latched data.

Next investigate PSG CPU-visible producers with the actual YM2149/JT12 RTL and
actual T80 read/write strobes. Record address/data writes, reset and selected
DI_Reg read events across both56MHz phase alignments, minimum turbo cadence,
WAIT, pause and restore. Establish whether each CPU-readable producer is held
for the required read window; exclude audio counters or external port sources
that do not share that contract. Register address/data stability during an
ordinary IN must be proved independently of the raw IM2/M1 exclusion proof.

If the ordinary read window cannot qualify a narrow data pair, investigate a
source-owned56MHz read-return register. It gives the existing decode a full
56MHz cycle before returning a short registered byte to112MHz. Prove that its
additional latency is settled before the real CPU input capture at every legal
read, including reset, consecutive address/data writes, port reads and both
chips. It must preserve guest/video cadence and avoid stale first reads.
Adding a112MHz first-capture register directly to the current cone would retain
the same failing first-capture relationship and is not sufficient.

Separately, baseline Slow85 u765state[5]→hds fails-.020ns. The reviewed reset
branch assigns state to COMMAND_IDLE outside CE, while hds assignments lie in
the functional CE branch. Therefore the byte-count→seek proof cannot simply
be extended to this state source. Review every head-write predicate and the
first post-reset CE: COMMAND_IDLE must not consume a newly reset state through
head data, and every normal state launch/head capture must have the proved CE
spacing. Then test actual controller head-command/reset boundaries and query
exact fitted state/data-pin scopes before considering a narrow pair. A
latency-preserving head-decode repair is the alternative if that proof fails.

CPU IR/MCycle→flags/WZ/register-file decode remains a third investigation.
Restore bypasses and reset priority must be classified per producer/capture
group; phase observations are not an exhaustive opcode or gate-hazard proof.
DI_Reg→WZ is an ordinary input-data handoff and is not covered by IR/MCycle age
evidence. Preserve all negative reports, ordinary reset and related PLL timing.
No new fit until a correction/proof and immutable inputs are reviewable; no
assembly or deployment until physical timing and safety gates pass.
