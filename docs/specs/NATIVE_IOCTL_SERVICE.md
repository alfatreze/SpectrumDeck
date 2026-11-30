# Bounded native IOCTL service

`src/companion/native_ioctl_service.c/.h` replaces the *wait strategy* of the
native ROM/media helpers with a cooperative state machine. It is not installed
in production firmware yet. It queues one immutable descriptor and performs at
most `min(budget, 8)` bounded callbacks per step; a busy/failed callback or an
incomplete status poll returns immediately. Zero budget does no I/O. This gives
the scheduler control between operations, not a measured frame deadline.

## Existing interface and lifetime

The supplied read/write hooks address an explicitly bound **native IOCTL** bank,
using existing relative offsets. No absolute base or diagnostic bank is assumed.

| Relative offset | Service operation |
|---|---|
| `00` | Write byte count |
| `04`, `08` | Write high 16 / low 32 bits of file offset |
| `0c` | Write slot |
| `10` | Write download request |
| `20` | Write completion ACK; read hardware completion flag |
| `24` | Write guest routing index; read hardware error |

The service clears completion ACK, stages the descriptor, observes completion
clear, raises DOWNLOAD once, waits for real completion, reads the error, lowers
DOWNLOAD, raises completion ACK, waits for completion clear, and releases its
reservation. A terminal service can begin another transaction without reset.
The operation and error aliases are bound to the current native header and
hardware source in the test runner, with independent C offset assertions.

The initial `claim` callback is a necessary external integration gate: it must
reserve the **whole native lifetime**, exclude companion traffic during staging
as well as the request, and establish an idle loader with request/old-request
low and completion clear. Current MMIO download/completion flags alone have not
been proven to establish that condition. This implementation does not silently
substitute those flags for an authoritative idle/owner contract. `release` must
be bounded and return success only after ownership is released. A false return
retains the reservation for a later retry, including shared transport drain.
Failed writes must mean no side effect occurred. An
ambiguous write result is not supported by retrying it.

Cancellation before issue can release an unused reservation. After issue there
is no native hardware abort: cancellation and caller-specified timeout mark an
abort result but continue servicing the real operation through ACK and clear.
Read/write failures retain the current phase and ownership. If the host or bus
never recovers, ownership can remain held indefinitely. Timeouts never fabricate
completion, reset the shared transport, or permit another transfer to overwrite
an owned buffer. First cancellation/timeout reason wins.

The caller supplies a working millisecond clock and an explicit timeout of
1..INT32_MAX ms; unsigned elapsed arithmetic handles rollover. No latency was
guessed. Callbacks themselves must be bounded for a useful scheduling guarantee.

Normal data requests reject offsets whose low word is `ffffffff`, because the
actual legacy FSM treats that low-word value as GETFILE regardless of the high
word. Explicit filename requests use the sentinel and require zero bytes/offset
in the API descriptor. Data offsets/ranges must fit 48 bits. The service accepts
explicit file offsets and does not invent or change the old sector-to-offset
calculation. Zero-byte native requests retain the hardware no-command path.

This service does not mark ROM loaded, validate media/model/dependencies, read a
filename response, change guest reset permission, or launch the guest. A caller
must keep a partially loaded launch image held/reset and commit launch permission
only after independent validation and successful completion. Filename parsing,
disk-service scheduling, stable metadata claims, actual reservation binding and
guest hold remain integration work.

## Evidence

Run `python3 tools/test_native_ioctl_service.py`. Host ASan/UBSan tests cover:

- Budgets 1–9 and the eight-callback cap, plus zero-budget and terminal no-poll.
- Exact descriptor staging, 48-bit offset, zero-size/filename/range guards and reuse.
- Each of 22 fallible callback positions failing once, without duplicate issue.
- Cancellation at 22 step boundaries; unavailable acquisition; failure while
  draining; delayed host completion and completion clear; invalid status/error.
- Remote error 3, wraparound timeout after issue and timeout before acquisition.
- An intentionally unsafe cancel implementation fails the occupied-release check.

RV32I objects compile with 0–48-byte function frames (before callback nesting).
Source/generated/tool/stack hashes and output are in
`research/companion/diagnostic-target/native-ioctl-service-results.json`.
These are modeled-register host tests and an unlinked RV32I object, not native
Pico/APF/guest execution, worst-case frame timing, or device qualification.

The follow-on `tools/test_native_companion_cpu.py --island` now supplies a
separate explicitly configured reservation bank and actual native IOCTL bus.
It links this service on the real Pico with the companion parser/application
and input, shared broker/APF path and unchanged native loader FSM. Four native
and 72 companion commands pass, with occupied-native cancel/drain, retry,
unseeded two-game CRC mount and full256-byte private copy. Its finite complete
service iteration peaks at123108cycles, about8.79ms only at nominal14MHz;
renderer and product worst-case work are excluded. Evidence:
`native-companion-island-results.json`. The frozen APF terminal-receipt binding
also passes this fixture (`native-fullcore-bindings-results.json`).

The reservation bank's guard test covers held requests, occupied/nonidle/
undrained release rejection, exact staging and read-error/write-index aliases,
range, partial, alignment, decode, selection and reset. Deliberately permitting
release while transport is busy fails (`native-bus-guards-results.json`). Its
parent predicates remain part of the integration contract. The finite probe
never commits guest launch; no product boot/media/physical qualification follows.
The current isolated full-core map/fit measures implementation with the guest
held and does not replace the installed diagnostic.
