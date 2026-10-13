# Diagnostic host-facing bridge reads

13 October2026. Logical bridge response selection and serial-path simulation;
not a full physical top or deployable package. Production APF files are unchanged.

The actual bridge emits0181 with parameters in F8001020..102C: high16 offset/
slot16, low32 offset, payload bridge address and byte count. The parameter and
response pointers read at F8001004/1008 remain20/40. They are offsets within the
target command block. The70000000 test descriptor pointer is unused by read48;
no additional parameter/response RAM is needed for this read-only diagnostic.
Filename/open commands0190/0192 do need structures; they remain excluded.

`companion_diagnostic_bridge_mux.sv` decodes explicit aligned F800 host/target
registers,64 slot-table words and three build-ID words. Unsupported reads return
zero, unsupported writes do not reach APF. Unknown/mirror/unaligned addresses
are excluded. Response-source selection is captured on each read edge and held
until the next read; it does not follow address changes during serial prefetch.
The actual core_bridge_cmd read register updates on that edge, with combinational
endian conversion. There is no additional data pipeline or byte swap in the mux.
Payload routing remains a separate accepted-owner buffer path in the final top.

Logical strobe tests use the actual lifetime APF FSM/mailboxes/lifecycle, with a
source-derived vendor table latency model. Ready-to-Run before Exit, read48
parameters including highoffsetBABA/slot0345, pointers20/40, held source, consecutive
valid/unmapped requests, zero/masked writes, table ID/size and modeled build-ID,
occupied Reset Enter and late error result pass. Switching to current-address
selection fails the held-response observer. Modeled table behavior is not a
vendor altsyncram packing/latency qualification.

The serial test drives actual SPI port edges/tri-state turnaround through the
inherited io_bridge_peripheral FSM. APF reads return the previously buffered
logical word, not the newly addressed word. Priming, command polling, all read48
parameters, endian0, zero masks, table accesses and occupied Reset Enter/error
completion pass through serial pins. No internal PHY state/read register is
seeded. A current-address mux mutant returns the wrong initialized prior word.
The negative ignores only its discarded first response (uninitialized APF read
register exposure) to reach this stronger buffered-word observer. The positive
requires first response zero and all serial data known throughout.

Icarus rejects inherited procedural inout-reg drivers and late declarations.
`prepare_apf_spi_sim.py` creates a simulation-only declaration adapter: explicit
net ports/drive registers, resolved-wire RX reads and relocated declarations.
Exact reverse transform reproduces the original source. FSM, actions, constants
and timing statements are retained; production/synthesis source is untouched.
This is declaration-adapted simulation, not an unmodified vendor compile or a
claim about vendor four-state port semantics/electrical behavior.

Initial compiler error, ambiguous reverse-anchor failure, host-drive enable/Z-
edge response-sampling fixture failures, negative-observer mismatch and directive
syntax failure are preserved under build/companion-bridge-spi-test/-negative.
Recovery changed only simulation adapter/driver/observer; no APF FSM or hardware
mux repair was made after the initial logical proof. The driver establishes high
clock while deselected before assertion and waits for a resolved-low first
response edge, rather than interpreting release toZ as a response clock edge.

Evidence: bridge-mux-results.json/-negative-results.json and
bridge-spi-results.json/-negative-results.json, source/generated/failure hashes.
Ideal clocks/one conservative serial rate/modeled host and datatable; not real
board/PAD/allrates/CPU/fulltop/metastability/vendorRAM/physical timing/Pocket proof.
Next bind safe physical pins/real PAD/runtime file-size and payload ownership,
accepted-epoch host-finished contract, then close actual source/QIP/initializer/
clock/reset/SDC map/fit gates before assembly or card testing.
