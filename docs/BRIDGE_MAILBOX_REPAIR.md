# Bridge transfer and reset repair

Implemented 10 October 2026. The archived candidate has completed fit and standard timing analysis, which still fails. The subsequent input-crossing revision is simulation tested and awaiting synthesis; Pocket validation remains open. The source snapshot is recorded in `research/baseline-repair/bridge-mailbox-repair/input-manifest.json`.

## Transfer contract

The supervisor runs on `ce_7mp`; the APF command handler runs on `clk_74a`. These are related clocks, but the previous request polling did not make separately sampled payload fields coherent. A one-entry mailbox now carries the entire 198-bit command plus an epoch bit. Its source captures the payload and holds it until the destination consumes it and an acknowledgement returns through three local synchronizer stages. The destination waits two additional settling edges after recognizing the synchronized request. Backpressure prohibits reuse of the holding registers.

The supervisor holds its write strobe until `command_received` reports consumption. The adapter submits once per asserted strobe; a stalled supervisor cannot submit duplicate commands. APF-facing parameters and filename pointers use bridge-local captured registers.

The reverse mailbox carries a coherent 54-bit status snapshot plus the command epoch. Ack/done/error fields from a previous epoch are suppressed. Metadata-update events remain independent of command completion. Status publication may coalesce intermediate levels, so the IOCTL machine accepts completion without requiring a separately observed busy acknowledgement. An update is cleared when its snapshot is accepted; a simultaneous new host update wins over that clear.

There is one outstanding command. This does not implement cancellation of an APF operation already accepted by the host, a timeout policy, or a general queue. Raw reset asserts both mailbox domains together and cancels local pending state; each domain releases on its own clock. Independent assertion of only one domain is unsupported.

## Reset and IOCTL behavior

Two preserved three-stage chains provide asynchronous assertion and synchronous release. Functional supervisor and target-command state use their domain's released reset. The host-command FSM remains alive to receive ResetExit. The raw reset timing exception is limited to the six release-chain registers.

Zero-length non-filename reads complete without requesting a block. Failed block reads terminate before emitting data bytes. MMIO `0x40000024` exposes the three-bit APF error. Filename operations retain their returned error. The existing firmware does not yet consume this new error register; the future machine/storage adapter must use it and implement deadlines and explicit failure propagation.

## Disk arithmetic

The variable `TRACK_TIME / sectors` divider is replaced by a 256-entry, 20-bit synchronous lookup. Table generation preserves the original 20-bit truncation and the zero-sector fallback. Track-info reload adds one CE step before committing the lookup result. Sector counts 0–255 were checked at CYCLES 1800, 4000 and 10000. Disk behavior and media compatibility still require guest and hardware regression.

## Constraints and qualification

Mailbox payload paths have explicit 20 ns maximum and 0 ns minimum delay bounds. Only each toggle's path to the first synchronizer stage is cut. Later synchronizer stages and local logic remain timed. TimeQuest's installed SDC implementation includes clock latency in these bounds; fitted path delay and skew must be reviewed against the capture window. Collections must resolve or the audit stops. No asynchronous clock-group cut was added between these related clocks.

Broad u765 `i_*` destination multicycles and the RPM timer's eight-cycle destination exception were removed. Other legacy exceptions remain unqualified; see the ledger below. A successful tool exit is insufficient for release.

| Remaining family | Evidence / risk | Required proof before sign-off |
|---|---|---|
| CPU hierarchy from/to 2 cycles | T80pa alternates polarity, limiting the main CPU CEN to every second edge; hierarchy-wide endpoints include wrapper/boundary paths | Enumerate matched registers; prove launch and capture intervals for every path; constrain eligible internal endpoints only |
| Tape hierarchy from 2 cycles | Tape CE is intermittent, but `act_cnt` and some service registers advance every system edge | Separate CE-protected state from service registers; use ordinary timing for service paths |
| SAA / turbosound destination 2 cycles | SAA writes use `old_wr && !wr_n`, outside the audio CE guard; a hierarchy-wide CE claim is insufficient | Prove CPU bus/strobe hold and phase or introduce a verified transfer; scope internal audio exceptions independently |
| Remaining floppy buffer/state exceptions | RAM reads, CE state and SD service logic have different update intervals | Match actual netlist endpoints and prove each interval, including fast mode |
| Guest reset/configuration and ULA→SDRAM false paths | Legacy functional/architectural assumptions | Classify each signal's stability and receiver; verify reset recovery/removal or handshake where applicable |
| Unconstrained top-level I/O | Prior audit lists unused and potentially active ports together | Classify actual driven/received ports and check board/SRAM timing requirements |

## Verification

`python3 tools/test_bridge_mailboxes.py` runs the mailbox, adapter, actual APF command handler, extracted actual IOCTL block, and lookup fixtures. Coverage includes 301 coherent transfers, three clock ratios, 16 reset cancellation points, a stopped destination clock, 100 held-strobe commands, epoch rejection, 48-bit carry, 0/1/1023/1024/1025-byte reads, immediate completion and errors. The IOCTL fixture mocks APF timing; the bridge fixture separately exercises the real command handler. Neither substitutes for full machine simulation or Pocket testing.

Existing pause-enable and real-firmware/ROM regressions pass. u765 elaborates with Verilator, with existing warnings. Two early Quartus attempts failed because the lookup instance referenced block-local state as module signals. Those logs are preserved; state/busy are now explicit module signals. Attempt 3 starts from a new verified snapshot and runs map → endpoint/clock gate → fit → all-corner STA → fitted audit. Assembly and deployment are absent from this flow.

## Completed fitted evidence and subsequent revision

The archived attempt-3 has all-corner worst setup −4.066 ns and hold −0.045 ns. Recovery/removal are positive at all four reported corners. At Slow 85C, command payload setup/hold is +12.678/+1.967 ns and status payload setup/hold is +14.776/+0.567 ns under the explicit bounded-delay constraints. These mailbox figures alone do not qualify the full design or other corners. Clock coverage has zero no-clock, multiple-clock and generated-clock issues; 28 input-delay and 214 output-delay omissions still need active/static classification.

The local follow-on source adds `guest_release` and `controller_release`, for four preserved three-stage reset chains (12 registers), and a third bounded mailbox for controller snapshots. It does not change the archived candidate. Details, transport bounds and remaining IOCTL work are in [INPUT_CROSSING_REPAIR.md](INPUT_CROSSING_REPAIR.md).
