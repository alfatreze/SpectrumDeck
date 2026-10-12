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
