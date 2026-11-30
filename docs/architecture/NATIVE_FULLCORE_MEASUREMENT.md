# Full-core shared transport measurement

16 October 2026. This candidate measures the physical implementation of the
shared native/companion path with the Spectrum hardware retained. It is not a
card-ready integration build. The installed V13 diagnostic remains unchanged.

The immutable export and source hashes are in
`research/companion/diagnostic-target/native-fullcore-preparation.json`.
Its base is the preserved low9 WZ / PSG-return full-core reference. Twelve APF
inputs remain byte-identical. The native IOCTL state machine is unchanged apart
from its previously reviewed dedicated supervisor clock binding. All guest IP
and external pin assignments remain. A separate guest interlock gates the CPU
functional reset; it does not gate the guest download/memory interface reset.

The supervisor uses the generated nominal14MHz PLL output and linked RV32I
protocol exerciser, with16KiB ROM and16KiB work RAM. The exact12748-byte program
passes native/companion contention, cancellation/drain, unseeded two-game
CRC mount and full256-byte copy in simulation. An include-dependency-tracked
rebuild reproduces the frozen ROM exactly. All generated executables, linker
map, included headers and compiler versions/hashes are retained separately
from the historical source files copied with the reference. The historical
`main.c` in the export is not the source of the substituted probe ROM.

The explicit measurement allocations are native40000000, companion50000000,
reservation53000000, guest-control54000000 and CPU observer60000000. The BRIDGE
payload also uses numeric60000000 on a separate bus. This is not a general
product MMIO allocation or a drop-in replacement for the old native metadata
read bank. CPU observer writes are inert on FPGA. The finite probe requires
synthetic host/media fixtures and never commits guest permission. It contains
no product renderer/native boot path and cannot be deployed as a launcher.

The frozen APF derivative exports command acceptance, raw008A execution and a
terminal response event without editing APF source. Its internal command
mailbox is synchronous on clk_74a; the tagged transport handles the supervisor
crossing. Terminal receipt is tagged with owner/ticket and cleared on each new
acceptance. Host payload-before-terminal/no-late-write remains an external
contract. Update events cross through a two-record bounded channel. Overflow
preserves prior data and forces guest hold. The old native pending latch still
overwrites unread native events, so product metadata claims remain work.

The first map uses ordinary timing for all functional and CDC paths. It retains
clock definitions and uncertainty, with no false paths, multicycle paths or
clock groups in the source constraints. Negative mapped and fitted slack is
expected to characterize the remaining CPU/FDC/control/CDC/SPI problems; it
cannot be turned into an exception without an endpoint-specific proof. The
fitter settings are inherited from the frozen reference, including high
performance effort and physical synthesis settings. Fitted retiming and
actual clock/packing changes must be reviewed after fitting.

Pre-fit review includes retained Pico/mainT80/GST80/FDC/integration scopes,
register and RAM clock sources, exact PAD counter/key startup attributes,
resource/memory rows, effective constraints and ordinary four-corner endpoints.
External SPI/PAD/memory I/O budgets and physical CDC/reset/PLL realization remain
measurement limitations and release gates. Fit success alone permits neither
assembly nor deployment in this task. No timer is restarted.

The live VM root and worker IDs are in `VM_CONTINUATION.md`. Map and audit
workers inspect only this candidate. A fresh no-active-Quartus/>1GiB available
memory guard runs immediately before the one authorized fit. Runtime references
are latest full-core1h38m06 and older1h27m35–4h41m, plus audits and placement
variability. Companion-only SignalTap's27m55 does not predict this build.

## A1 rejection and A2 recovery

The first map exposed a stale source-selection mistake: the exporter copied the
old linear payload counter from the source checkout, while V13 used a separate
qualified balanced implementation. A1's estimated length-to-result path reached
152.061ns (Slow0 slack−138.858ns), so it was rejected before fitting. All inputs
and reports remain preserved. A2 changes only that file to exact V13 hashc11cca4f…
and adopts it in the source checkout to prevent recurrence. Fresh672259function
cases,1027cycle-equivalence commands and partial-word negative pass; linked
Pico/island and exact APF binding tests retain identical results/cycle counts.
The actual full-core PAD source has19heartbeat bits, giving87selected startup
FFs; the earlier standalone86count does not apply. Two inherited audio-FIFO
Gray-pointer synchronizer false paths appear as vendor HDL-embedded SDC; their
mapped endpoints are confined to that FIFO. No user exceptions were added.

A2's map, audits and one fit are connected by a single guarded build worker.
It refuses stale counter sources, input/ROM/RAM/clock/PAD/coverage/constraint
mismatches, duplicate fit attempts or a busy/low-memory VM. This does not create
a recurring timer or permit assembly/deployment. See continuation for live IDs.

## A2 fit launched

The corrected map completed in15m39 with zero errors; its source hashes remained
unchanged with settings export disabled. The all-corner/clock/PAD review passed
for a measurement fit. All29RAM groups/926clock pins retain their reviewed
owners;87PAD counter/key FFs retain LOW/dont-care0. All4096mapped ROM words match
the linked probe. The former152ns counter path is gone; the retained T80
IR3-to-IncDecZ path is the Slow0 setup worst case at−10.732ns/data19.395ns.
Strict CDC/reset/hold and external I/O findings remain explicit release gates.

Exactly one fitter started07:17:36UTC/08:17Lisbon, with8.89GB available and no
other active Quartus job. See `native-fullcore-fit-launch.json` and continuation
for its root/PIDs and current status paths. No assembly or deployment is queued.
