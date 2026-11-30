# Diagnostic clocks and APF lifecycle

13 October2026. Pixel PLL and boot/reset boundary preparation, with isolated
source exports. Full physical APF top, constraints, map/fit and device gates
remain open. Original APF files, production core_top and frozen candidate IP
are unchanged.

## Pixel PLL

Quartus Lite25.1std for5CEBA4F23C8 generated two12.288MHz outputs, duty50%,
from74.25MHz: phase0ps and20345ps (requested90degrees; encoded89.99977degrees
at the requested frequency). Vendor generator reported legal settings. First
attempt crashed in bundled Java JIT `NamespaceCmd.findNamespaceVar` (exit134);
source request, worker, generation log and JVM crash report are preserved.
Identical parameters recovered with `JAVA_TOOL_OPTIONS=-Xint`. Each launch
checked at least1GiB VM free space; no map/fit ran.

`prepare_diagnostic_pixel_pll.py` verifies every generated artifact hash and
exact frequency/phase/duty fields before exporting vendor RTL plus a corrected
QIP under diagnostic/ip/pixel_pll. Correction removes exactly one generated
self-QIP reference, preserving original QIP/log/RTL hashes. No generated RTL
was rewritten. Retain applicable Altera IP terms. SOPCinfo GUI actual-frequency/
phase fields remain zero, so they are not treated as observed clocks. Wrapper
parameters and legal-generation reports do not prove actual routed frequency,
phase, clock coverage, DDIO timing, half-cycle paths or all-corner closure.

Existing mapped/reviewed112/56/7MHz main PLL is copied byte-for-byte from its
preserved QIP-recovery candidate into diagnostic/ip/supervisor_pll. The new
`companion_diagnostic_clocks.sv` connects its7MHz output and the two pixel PLL
outputs. Parent owns PLL reset/lock-loss recovery; PLL lock loss is not host
drain permission. Related generated clocks keep ordinary checks until a
reviewed specific interface/physical-bound policy proves otherwise. No SDC or
blanket asynchronous groups are emitted here. Clock-wrapper Icarus interface
elaboration intentionally ignores the unresolved vendor primitive; it is not
a vendor clock simulation or frequency measurement.

`companion_diagnostic_silence.sv` emits zero data and LRCK divided by256 from
master12.288MHz (48kHz only at actual master frequency). Four ideal256-edge
frames/all-zero data/reset pass. It does not qualify physical audio/DDIO pins.

## Reset Enter versus transport lifetime

The inherited bridge used APF `reset_n` for its transfer reset. Reset Enter
therefore clears an outstanding target and prevents the target Ready-to-Run
queue from executing before initial Reset Exit. Diagnostic-only
`prepare_companion_lifetime_bridge.py` separates this: host Reset Enter/Exit
still update the requested-run output; transfer FSM/mailboxes receive an
explicit parent cold-lifetime reset. The previous port-only derivative and
production source remain intact. Exact reversal checks show only the module
name/new input/reset-release source delta beyond the existing observation ports.
This behavioral derivative needs full-target qualification before deployment.

`companion_diagnostic_lifecycle.sv` uses the acknowledged CDC mailbox for ordered
Run/Stop commands. A source-clock Reset Enter is queued even if Exit follows
between supervisor edges; Stop is acknowledged only after full drain and a
stopped CPU interval. The latest requested Run follows that acknowledgement.
Repeated Stop requests can coalesce while Stop is pending; they cannot discard
the pending stop or let a queued Run overtake it. Reset Exit starts a drained CPU; Reset Enter blocks new admission and
holds cancel while keeping the CPU/transport alive until full quiescence.
A new Exit during drain does not revoke cancel; restart follows an actual
stopped interval only after drain. Full quiescence is frontend ownership idle
plus no pending guarded-copy request/response or held publication. Local APF
FSM idle alone cannot justify restart. Cold reset belongs only to an initialized,
known transport lifetime; arbitrary occupied cold reset/PLL loss is not qualified.

`companion_diagnostic_supervisor.sv` has opt-in LIFECYCLE_CONTROL. In managed mode
CPU reset/admission/forced frontend cancel bind to this controller; transport,
reader, register banks and display retain lifetime resets. Register faults are
not silently cleared on CPU restart. Shipping firmware must define recovery
from them. Default unmanaged mode retains earlier probe behavior; neither mode
allocates production slots/windows. Native proof explicitly enables managed
mode and ties the actual diagnostic APF requested-run output to it.

Tests: ideal lifecycle policy passes occupied Enter, early Exit, drain/restart
and idle/cold transitions. Removing the drain prerequisite produces the expected
premature CPU-reset failure. Unequal-clock single-source-cycle Enter/early Exit
passes; the preserved level-only implementation fails with short Reset Enter
lost. Initial mailbox test retained the old immediate-cancel-clear observer;
its fixture/log were preserved, and the observer now allows cancel to remain
held until Stop acknowledgement, with CPU/admission still off. No RTL repair
was made for that fixture correction. Actual derived APF FSM plus lifecycle issues0140
before0011, receives0181, preserves an occupied request through0010 and early
0011, and observes late completion. Modeled full-front-idle is deliberately
withheld beyond actual target-idle; CPU remains in cancel until released.
Datatable/host are modeled. This is not full CPU/broker/payload occupied-reset
proof or a real host no-late-write observation.

Native managed-lifecycle replay uses unchanged linked C/title-loop firmware,
Pico, registered ROM/poisoned byte RAM, actual APF/broker/payload/result/drain,
typed pad crossing and complete title display.25 commands and153600 oracle pixels
pass;1319380 CPU cycles to marker/1537442 to display observation,640 observed
stack bytes and89018 maximum whole-step cycles. Finite247-byte one-game catalog,
ideal clocks/emulated receiver/host; no occupied Reset Enter injection in this
native profile. End-to-end C restart/copy/publication/host-late-write recovery
and broader deadline cases remain gates.

Next finish physical APF adapter/real PAD/safe unused pins, bridge endian/read
mux and parameter/response structures, explicit slot/file-size/runtime firmware,
accepted-epoch host-finished contract, effective source/QIP/initializer/license/
clock/reset/SDC closure. Then review map resources/clocks/CDC/I/O, report measured
fit estimate before launch and require all-four physical corners/packing/safety
before assembly or a card package. No scheduler was recreated.
