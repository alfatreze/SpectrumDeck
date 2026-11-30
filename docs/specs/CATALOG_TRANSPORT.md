# Catalog transport ownership and binding gate

12 October2026. `src/companion/catalog_transport.c` is a bounded coordinator for the catalog polling backend. It is host-tested and compiles for RV32I. It is not connected to production APF/MMIO hardware or firmware.

The coordinator reserves one command and its payload buffer through callbacks, issues one positioned read for an explicitly supplied slot, retains a private256-byte payload and publishes bytes only after exact-length successful completion and acknowledged drain to idle. It does not retain the parser's temporary output pointer. Cancel and deadline expiry abandon the result; the service routine must continue handling late completion, acknowledgement and idle before releasing ownership. A timed-out command cannot be made idle by a software timeout. If the host never finishes, ownership remains occupied and requires a separately proven hardware recovery.

The adapter initializes once per proven drained hardware lifetime. Reset or remount must cancel/service the occupied lifetime; reinitializing its state would lose ownership. Only one caller may own this coordinator. A mismatched request during a pending read fails without issuing another command. Invalid lengths/overflow and missing callbacks fail before issuing work. Callbacks must return promptly. A wrapping millisecond clock and timeout1..INT32_MAX define the deadline; hardware/firmware must supply that clock.

## Actual source findings

| Existing interface | Consequence |
|---|---|
| `host.h` IOCTL registers0x40000000..24; core_top write decode configures size/offset/slot/download | Existing download service can issue file reads, but it is not a supervisor catalog transport |
| IOCTL state1 reads up to1024 bytes into APF bridge RAM at bridge address0x60000000; states6..9 stream those bytes into guest media | Catalog reads cannot reuse this path without guest write ownership and routing changes |
| Bridge RAM port B has address `ioctl_addr[31:2]` and feeds `bridgeram_rd_data_ioctl` | No supervisor-readable catalog buffer address/data pair is exposed in the reviewed MMIO bank |
| Read0x40000020 is `ioctl_complete`; read0x40000024 is error, while write24 is index | Completion must be checked with error; index writes must not be confused with error reads |
| IOCTL state10 waits for completion acknowledgement before returning to idle | Acknowledgement alone does not prove that the command mailbox/host/buffer has drained; explicit observed idle is required |
| MMIO live-word bank and firmware header expose no exact delivered-byte count or transfer-idle status | Required transport hooks cannot be honestly implemented by invented register reads or presumed byte counts |

The caller supplies the slot; no slot ID, new MMIO address or buffer region is allocated by this module. The test slot0x345 is synthetic. Current hooks (`acquire`, `issue`, `status`, `copy`, `ack`, `release`, `now_ms`) describe required hardware observations, rather than an implementation of those missing interfaces. `issue=false` must mean no host operation started; `acquire` must reserve a proven drained mailbox and buffer. `status=IDLE` must exclude a future late completion for that owned command.

Next: implement and test a companion-owned command/payload interface in the independent diagnostic target, with explicit arbitration against existing disk/ROM service, exact length/error/idle and monotonic clock. Exercise the actual bridge command/mailbox/BRAM endpoints with back-to-back requests, late completion/reset, payload byte order and buffer boundaries. Then bind the C hooks and link measured diagnostic firmware. Retain clk_74a APF ownership and reviewed mailbox CDC; no production hardware mutation or deployment is authorized by passing host models alone.

## Evidence

`tools/test_catalog_transport.py` runs ASan/UBSan over256 payload lengths, stable owned payload despite subsequent buffer changes, exactly one outstanding command, delayed completion/ack/drain, short/error/copy failures, exact timeout across rollover, cancellation before/after copy, late drain, acquisition contention and bounds. It also runs the actual catalog string continuation over a modeled command/buffer backend, verifying exact bytes, three sequential commands and parser cancellation followed by transport drain. RV32I compile/stack measurements and source hashes are recorded in `research/companion/catalog-reader/transport-results.json`. These tests do not qualify actual APF latency, idle observability, firmware allocation or Pocket behavior.


## Isolated payload interface preparation

`companion_payload_buffer.sv` now captures up to256 bytes of bridge writes into the actual template dual-clock registered BRAM primitive. A64-bit word-coverage map counts unique observed bytes (last word clipped to the requested size); duplicates cannot inflate the count and untouched RAM contents cannot count as received data. Completion settles the final beat before publishing count/error. Published payload is protected from late writes. A release request remains pending until an explicit `command_drained` input permits reuse. Short fills produce a local nonzero error; APF errors are preserved. BUFFER_BASE defaults to a disabled zero configuration; the eventual target must supply an explicit aligned/nonwrapping address window. Test base0x60000000 is synthetic and does not allocate or arbitrate the existing IOCTL window.

All start/completion/release/status inputs are currently in clk_74a. CPU RAM reads are registered on cpu_clk, and software must only use them after the future coherent completion/status crossing establishes ownership. Local cancel must request release and continue drain, not reset the occupied module. Reset is only for a proven drained APF lifetime. `command_drained` is a required external proof signal, not derived from a guessed idle register or target_done alone. The current controller has no production MMIO or real command/mailbox connection.

Evidence `payload-buffer-results.json` records actual BRAM extraction hashes and256-length simulation. These tests are not full APF/device or physical memory/timing qualification. Next: real command mailbox/FSM composition, coherent status/length/error and release crossing, explicit legacy disk/ROM exclusion, then guarded MMIO read-port binding.


## Actual command/mailbox composition evidence

`tools/test_companion_bridge_payload.py` combines the unchanged `core_bridge_cmd`, `bridge_mailboxes`, `cdc_mailbox`, reset release, template BRAM and the payload controller. The fixture decodes the actual198-bit command packet, reserves the payload on command_valid acceptance and verifies read48 parameters, payload byte order and count across12 commands/six lengths with separately observed busy and immediate completion. Previous completion is cleared by the real new-command acceptance. The unused datatable is stubbed; host APF responses and writes are emulated.

The `--stale-epoch-negative` fixture reserves capture before command acceptance with an unqualified old completion level; it fails with “stale command completion captured”. This provides a concrete counterexample for bypassing the accepted-command epoch. The missing original synch_3 dependency was recorded before exact extraction from unchanged common.v. Source/extracted-common/generated-fixture hashes and original negative output are retained.

The fixture observes internal command_valid/tstate/queue for test composition; those signals are not newly exported production interfaces. Its local drain observation requires actual FSM idle/queue cleared plus the emulated host finished, and is not a proof of arbitrary host late-write/reset behavior. Supervisor completion/length/release CDC, command arbitration, guarded MMIO and physical/device qualification remain required. Evidence: bridge-payload-results.json and bridge-payload-negative-results.json.


## Coherent result and release preparation

`companion_payload_mailbox.sv` now carries an accepted-command32-bit ticket,9-bit observed byte count and3-bit error from clk_74a to the supervisor through the existing acknowledged bundled-data `cdc_mailbox`. It reports one completion per ownership lifetime and holds the destination message until result_take. A second mailbox carries release tickets back; a held source release request submits only once, and stale/no-owner tickets are consumed without releasing a current owner. The caller must prevent a new accepted command until buffer/result/release lifetimes drain and must never wrap/reuse a ticket while an old message could survive. The bridge ticket must be supplied by accepted-command ownership, not an unaccepted CPU request.

The component is not instantiated by core_top. Tests pass24 coherent status/error/length results, held status/take, no duplicate completion, stale/no-owner release rejection, held-request deduplication and joint reset with unequal release. Only joint reset assertion is supported by the existing mailbox; local supervisor reset during an occupied APF command remains prohibited without a separately proven recovery protocol. The mailbox requires bounded physical max/min payload constraints and synchronizer checks; these simulations do not add any timing exception or qualify CDC hardware. Evidence: payload-mailbox-results.json. Next: compose a command broker that observes acceptance and drain, excludes the legacy master and prevents new ownership until both mailbox lifetimes finish; bind the real read/status/release interface only after that evidence.


## Supervisor command ownership broker preparation

`companion_command_broker.sv` now captures one offered packet in the supervisor domain, gives legacy requests priority and excludes companion reservation while the legacy service is busy. It accepts only the configured aligned/nonwrapping payload window, a read48 command and1–256-byte length; default window0 disables companion admission. Grants transfer descriptor ownership, so producers must drop their offer on grant. Parameters remain fixed through mailbox receipt. The broker keeps strobe low until the previous receipt deasserts, then holds the new strobe until receipt. Only that receipt pulses accepted and consumes the ticket.

A reserved ticket is available before command strobe and must cross coherently with the command in the future tagged interface; raw CDC wiring would be invalid. Tickets saturate atUINT32_MAX without reuse. Completed commands keep the broker occupied until explicit command/payload/result/release drain. Neither completion nor timeout is treated as drain. Reset is permitted only at a proven globally drained transport lifetime.

The isolated fixture passes legacy exclusion/priority,24 captured commands, stale receipt separation, completion/drain separation, invalid length/window, seeded ticket-saturation boundary and legacy admission after exhaustion. An intentional PREPARE guard bypass fails with “old receipt accepted”. The first negative fixture sampled too late and timed out; its input/log are preserved, and the corrected observer checks each receiving edge. Evidence command-broker-results.json and command-broker-negative-results.json contains source/generated hashes. Inputs for receipt/done/drained remain modeled; this is not full actual APF/mailbox/payload arbitration or physical/device qualification. Next: compose the broker with actual mailbox receipt and new-epoch supervisor status, carry its reserved ticket to bridge acceptance, and prove drain before publishing guarded CPU buffer access.


## Tagged command crossing preparation

`companion_command_mailbox.sv` carries the broker's captured198-bit command, reserved32-bit ticket and owner bit in one231-bit acknowledged bundle to the bridge domain. The bridge sees coherent held data and may accept only while the33-bit owner/ticket receipt channel is ready. The supervisor receives a matching tagged receipt, holds its source-valid until receipt, then lowers it to drain acknowledgement. Source idle includes both request and receipt lifetimes. Both resets assert jointly and release locally; physical bundled-data constraints remain required.

Broker/mailbox composition passes18 transfers (17 companion, one legacy) with actual CDC handshake, coherent owner/ticket/descriptor, consumer backpressure, held-accept deduplication, delayed drain and joint-reset/unequal-release. Receipt advances the broker ticket only after downstream acceptance. Tests model downstream bridge acceptance/completion/drain; they do not yet replace those hooks with core_bridge_cmd and payload lifetimes. No raw separate ticket crossing is used. Evidence: command-mailbox-results.json. Next: route the held bridge-domain descriptor into the actual core_bridge_cmd local command port and return receipt only on its actual command_valid; compose payload result/release and explicit drain before publishing CPU buffer access. Preserve original IP and validate source/register/resource/clock constraints before integration or fit.


## Actual transport-chain composition

`tools/test_companion_transport_chain.py` now composes broker, tagged command crossing, unchanged core_bridge_cmd, actual template RAM, payload controller, result/release mailboxes and a tagged drain notification. The bridge-domain descriptor drives the real APF command port; receipt returns only on the actual internal command_valid acceptance. The reserved ticket remains bundled with that descriptor. CPU result/count/error are coherent mailbox outputs, and the broker retains ownership until tagged payload/result/release drain.

Sixteen commands pass, including15 companion reads and one modeled legacy offer, exact APF read48 parameters and payload bytes, busy/immediate completion, one actual stale-release rejection, short/error responses, and cancellation before late completion. The unused datatable is stubbed; host writes/results and legacy offer/busy are emulated. Full legacy IOCTL/disk/ROM services and arbitrary host late-write/reset behavior are not exercised. Local drain observes actual tstate/queue/command_valid with the emulated host finished; it is not a general host-idle proof. Initial declaration-order elaboration failure is preserved with its fixture/log; no functional RTL repair was required.

Test-only hierarchy observes acceptance/idle; production does not yet export them. core_bridge_cmd's local command interface is clocked on the bridge clock behind the new tagged crossing in this composition. A diagnostic wrapper must explicitly retain that topology and expose reviewed acceptance/drain outputs before synthesis. Guarded CPU buffer reads/status/release, MMIO allocation, clock source, C callbacks and linked firmware remain pending. Physical RAM/clock/CDC/timing and Pocket qualification remain separate. Evidence: transport-chain-results.json.


## Diagnostic exported bridge interface

The opt-in generator `tools/prepare_companion_bridge.py` derives a renamed bridge module with four observation ports: actual command acceptance, its coherent198-bit packet, local bridge reset release and local target idle. Idle requires the target FSM and every setup/read/read48/write/write48/getfile/openfile queue to be idle, with no command acceptance. It does not describe host activity, host writes or general command drain. The inherited functional body and license header remain unchanged; generation refuses source anchor drift and existing output replacement. The production source is preserved.

The exported-interface transport regression passes the same16 commands as the original composition, including short/error, stale release and cancel before late completion. Accepted descriptor assertions compare the exported packet with the actual command inputs. Evidence records a full-body reverse-transform check, a changed-width rejection, source/generated hashes and fixture/log. Hierarchy observations remain only in test assertions and the APF parameter oracle. This is diagnostic simulation preparation; a synthesizable transport wrapper, guarded CPU access, real legacy service exclusion and explicit host-finished contract remain required before binding firmware. No physical CDC, reset/late-host-write, timing, resource or device qualification is implied.


## Isolated transport control composition

`companion_transport_control.sv` composes the supervisor broker, tagged command crossing, actual template payload RAM, coherent result/release and tagged drain notification as synthesizable RTL. The APF bridge remains outside this module, connected through exported diagnostic acceptance/descriptor/reset/local-idle ports; the local command interface uses the bridge clock behind tagged CDC. A captured accepted owner/ticket identifies the current buffer. All legacy producers must submit through the broker, and legacy_busy must cover their whole external service lifetime. Default BUFFER_BASE0 disables companion admission. No production top-level wiring or address allocation is introduced.

Explicit bridge-domain host_finished must describe this accepted command epoch and guarantee no later payload write. Completion and local queue idle alone cannot prove that fact. Release requests are retained until that contract permits drain, including legacy releases. Ownership does not become available to a new broker command until payload/result release and tagged drain return complete. Both reset assertions must be joint; occupied local reset remains unsupported. Raw supervisor RAM output still requires a guarded request/response adapter before CPU publication.

The actual diagnostic bridge composition passes16 commands and16 delayed host-finished checks after result/release. An initial legacy release was lost during the delay, causing a timeout; failed RTL/fixture/log are retained and hashed, and the corrected legacy branch keeps the pending release. Deliberately bypassing host_finished produces the expected premature-ownership failure. Emulated host and modeled legacy offers do not establish full IOCTL/DSK/ROM arbitration or arbitrary host-late-write/reset safety. This is simulation evidence, with no Quartus synthesis/packing, physical CDC/timing or Pocket qualification. Evidence: transport-control-results.json and transport-control-negative-results.json.


## Guarded supervisor payload reads

`companion_payload_reader.sv` connects to the supervisor broker's accepted pulse/ticket, coherent result and registered payload RAM port. Its request carries a ticket and9-bit byte offset; response holds a byte/error until consumed. Successful authorization requires the current accepted ticket, a held error-free result, count1..256 and offset below that exact count. It captures the RAM address, waits for its registered response, then captures the selected byte. Denied requests publish zero/error. A held request submits once. Result take or a release matching the current accepted ticket blocks data immediately and latches revocation until the next accepted epoch; early cancellation cannot later publish an abandoned payload. Stale releases do not revoke current access. The acceptance-edge comparison uses the new ticket, avoiding a stale release matching the old ticket at that edge.

Actual template RAM tests pass32896 bytes for all lengths1..256,520 rejected requests, held request/response dedup and pending/held revocation. Removing both range guards intentionally leaks an out-of-length initialized byte and fails the observer. The actual bridge/control composition uses this reader for1926 copied bytes and28 rejected requests across16 commands, including stale ticket, out of bounds, legacy, short/error and early cancel. A failed stale-release/acceptance-edge integration fixture and reader/log are preserved and hashed before repair. These tests bind real transport/result signals with an emulated host and modeled legacy offers, not production MMIO or Pico firmware. The raw RAM port remains internal to the isolated composition; no address allocation, C callback binding, physical CDC/timing/packing or device claim follows.


## Supervisor frontend and coherent timebase preparation

The isolated signal-level `companion_supervisor_adapter.sv` captures a caller-supplied slot/48-bit offset/length into a held read48 descriptor for transport admission. It retains ownership through grant, accepted ticket, coherent result, guarded byte copy, result consumption, ticketed release receipt and transport drain. Stale acknowledgement does not release a current command. Cancellation before or after acceptance revokes copy, completes the submitted command and consumes its late result while retaining ownership until drain. The default base0 disables admission. This is an explicit diagnostic interface, not an allocation in the production supervisor MMIO bank.

`companion_millisecond_clock.sv` counts a configured supervisor frequency in the same domain as CPU-facing reads. Default0 and nonintegral-kHz configurations are disabled; no clock frequency is inferred from a PLL name. The configured7MHz divisor requires7000 edges per millisecond and the32-bit counter wraps. Tests use an ideal10ns clock to verify the cycle divider, including seeded rollover; they do not claim that testbench clock represents7MHz hardware. Bind the parameter and bus observation only after reviewing actual generated supervisor clock ownership. Reset is the joint transport lifetime reset, not timeout cancellation.

Modeled frontend tests cover descriptor capture/status/copy/stale acknowledgement, cancellation before and after acceptance, late-result discard, delayed release/drain, length/configuration guards and clock behavior. A deliberately removed transport-busy check fails with “busy drained early”. The actual16-command bridge/guarded-reader test remains a separate passing regression; this frontend is not yet composed into that chain. Evidence: supervisor-adapter-results.json and supervisor-adapter-negative-results.json. Next: actual frontend/APF composition, explicit diagnostic CPU bus binding, bounded C callbacks and measured firmware/raster. No physical CDC/clock/timing/packing or Pocket qualification is implied.


## Actual supervisor/APF chain composition

`tools/test_companion_supervisor_chain.py` now connects the supervisor frontend's offer/status/copy/ack/cancel to actual transport broker grants and acceptance, tagged request/receipt CDC, exported actual APF command FSM, template payload RAM, coherent result/release and tagged drain. Companion lifetime goes through the frontend signals; a modeled legacy offer has a separate low-level consumption/release path and cannot publish frontend status. The cycle-derived timebase advances in the same supervisor domain.

Seventeen commands pass (16 companion, one modeled legacy), with1926 guarded copied bytes and29 denied reads. Tests include stale acknowledgements/releases, short/error completion, busy/immediate host responses, cancellation before grant and after acceptance, late-result discard and withheld host-finished after completion/release. Removing cancel handling intentionally publishes a late result and fails the observer. An initial preaccept-cancel fixture wrongly applied the stale-ack no-release assertion after intentionally requesting cancellation; its fixture/tool/log are preserved, and only that observer branch was corrected. No RTL repair was required. Evidence: supervisor-chain-results.json and supervisor-chain-negative-results.json.

The host remains emulated; legacy offer/busy and host-finished are test contracts, not full native IOCTL/disk/ROM exclusion or arbitrary host-late-write/reset proof. Clock observation is a cycle-derived count under ideal142ns supervisor edges with a7MHz parameter, not measured physical frequency. Original production inputs are untouched. The next gate is an explicitly configured diagnostic CPU bus adapter and C callback binding, followed by actual Pico firmware, link/stack, raster and top extraction. Physical CDC/clock/timing/packing and Pocket qualification remain independent requirements.


## Diagnostic relative-register bus

The isolated diagnostic bus now defines version1 staging/status/copy/ACK/cancel/time registers with held-request deduplication, delayed guarded-copy completion and CPU-visible sticky fault handling. The exact relative map and ownership/error protocol are in [DIAGNOSTIC_TRANSPORT_ABI.md](DIAGNOSTIC_TRANSPORT_ABI.md); C definitions match the implemented RTL. No absolute production address or existing IOCTL register is reused. Direct bus tests and an actual PicoRV32 RV32I assembly probe pass separately from the actual APF chain. The probe uses a synthetic selected window, ideal test ROM and modeled frontend/copy/time, so full bus/APF composition and C callbacks remain pending.


The diagnostic relative bus now passes actual APF-chain register transactions, and the coordinator has tested C callbacks against that implemented ABI through supplied bounded register hooks. These remain separate from a linked C/Pico/APF execution proof. See [DIAGNOSTIC_TRANSPORT_ABI.md](DIAGNOSTIC_TRANSPORT_ABI.md) for transaction/ownership/error contracts, callback limits and the next integration gate.


The linked C callbacks/coordinator and seeded string continuation now pass on actual PicoRV32 through synchronous ROM, poisoned byte-banked RAM and the APF diagnostic chain. The finite probe and corrupt-payload counterexample are documented in [DIAGNOSTIC_TRANSPORT_ABI.md](DIAGNOSTIC_TRANSPORT_ABI.md), with measured ROM/globals/observed stack and explicit synthetic/host/catalog limits. Broader native catalog/media cases, final firmware/raster/top and physical/device qualification remain gates.


The unseeded catalog profile now mounts a generated canonical catalog and verifies CRC, bounded page/UTF-8 title and release/path through linked native C on the full Pico/APF chain. The34-command trace,12040-byte ROM/3184-byte globals/560-byte observed stack and CRC rejection are documented in [DIAGNOSTIC_TRANSPORT_ABI.md](DIAGNOSTIC_TRANSPORT_ABI.md). Final diagnostic application/raster/top, broader catalog/media/reset/legacy cases and physical/device gates remain.


A bounded diagnostic application now handles unseeded mount/page publication, cancellation, late drain, recovery and retry. Its native25-command Pico/APF proof and measured88173-cycle maximum step are recorded in [DIAGNOSTIC_TRANSPORT_ABI.md](DIAGNOSTIC_TRANSPORT_ABI.md). Read-count budgets do not establish frame deadlines; raster/input/top and worst-case native callback costs remain next gates.
