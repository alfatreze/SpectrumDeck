# Launcher boot coordinator

11 October 2026. `src/companion/boot_session.c` is a bounded, no-heap firmware decision module prepared during the diagnostic fit. It is not linked into production firmware and does not drive an FPGA reset register.

The Analogue Pocket skill review identified circular readiness: firmware cannot load the catalog until APF Reset Exit releases its CPU. This coordinator emits no task before Reset Exit. It has no APF Setup or Ready-to-Run API; these remain independent hardware handshake decisions. See `TECHNICAL_SPEC.md` and `ANALOGUE_POCKET_SKILL_REVIEW.md` for the reviewed source evidence.

After Reset Exit, tasks are issued once in font, palette, catalog order. Each carries an epoch, sequence and task kind. Matching successful completion advances; stale, duplicate, wrong-task and expired completions are rejected. Catalog success enters Library with the guest held; failure enters Recovery with the guest held.

Explicit Play from Library requests game preparation. Explicit native boot from Library or Recovery requests native preparation, including when the catalog is absent. Neither releases the guest until the adapter reports success and independently verified prerequisites: appropriate ROM/model/media/profile, neutral input and actual transfer completion. Caller approval is a trust boundary, not proof those actions happened.

Reset Enter invalidates the epoch, cancels the issued task and returns to Wait Exit. Timeout is caller supplied from measured per-task requirements; millisecond rollover and equality at the deadline fail safely. Ticks must be frequent enough not to miss an entire timer wrap. Counter exhaustion fails closed. Retry explicitly reloads font/palette/catalog.

## Integration obligations

- Initialize once per drained transport lifetime. After physical firmware reset, drain old completions before reinitializing counters; epochs are not durable across power loss.
- APF Reset Enter must assert hardware guest hold independently of CPU polling. `sd_boot_guest_held()` expresses desired permission and prevents no instructions until a hardware adapter implements it.
- Execute actual font/palette/catalog callbacks and validate data before reporting completion. Runtime deferred-slot handling must use its operation result without waiting for a new cold-boot `008F`.
- Abort or drain transport work after cancellation/timeout before reusing it. Discarding a ticket alone does not cancel an APF file transaction.
- Preserve an embedded loading/recovery display and controller route if launcher assets fail. Native preparation must not assume those optional assets exist.
- Load profile/recipe and prove prerequisites in game preparation. This module does not replace the launch executor, catalog reader, renderer or input owner.

No automatic launch, persistence, coherent pause or return-to-library behavior is introduced.

## Verification

### Production integration review

Source review at the 02:09 UTC check identifies the following concrete adapter boundaries; no production path has been changed:

| Existing path | Required integration |
|---|---|
| `main.c:1645` initializes menus, asserts `status0` reset, then performs a blocking 0x34000-byte ROM download from slot 0x200 | Start the companion and bounded asset service before guest ROM preparation; move ROM acquisition to explicit Play/native preparation. Retain native menu behavior through the adapter rather than calling this entire startup routine. |
| `main.c:1725` spins on completion, then marks ROM loaded and clears guest reset | Replace blocking service with scheduled polling, timeout and error qualification. Completion can also indicate failure; it cannot authorize guest release. |
| `host.h` names read/write address `0x40000024` as `SET_INDEX`; the MMIO bank returns `ioctl_error` on reads at that address | Use direction-specific names in the future adapter: transfer-error read and index write. Firmware currently has no explicit transfer-error read alias. Do not treat a completed read as a successful transfer or infer index readback. |
| `host.h` describes `IO_DEBUG_ON` as pause, but `core_top.sv` writes `debug_state` and uses it in `osd_active` | Do not use that register as a guest-hold mechanism. The actual pause route is separate and coherent pause remains unqualified. |
| `status[0]`, `init_reset` and guest reset causes are mixed into machine reset; `guest_reset_n` is currently APF-local reset release | Add separate hardware launcher permission with APF-reset-safe default. Firmware reset/status writes alone do not establish persistent independent guest isolation. |
| The linker exposes 16 KiB ROM and 16 KiB RAM | Link and report actual text/data/BSS/stack budgets before incorporating catalog/profile readers and task adapters. Compiling individual RV32I objects does not prove combined firmware fits. |

The existing filename special-offset protocol and `SET_ADDR_U/L` are not a general filesystem API. A companion asset adapter needs explicit deferred slot allocation, positioned-read buffer ownership and error/timeout semantics, while preserving disk service ownership. No guessed slot numbers or MMIO addresses are allocated by this preparation.

Run `python3 tools/test_boot_session.py`. The C fixture uses AddressSanitizer and UndefinedBehaviorSanitizer, then a freestanding RV32I compile rejects undefined runtime symbols. Cases cover no tasks before Reset Exit, ordered assets, missing-catalog native recovery, unverified launch refusal, ordinary Play, resets while loading/running, stale/duplicate completions, retry, exact deadline across clock rollover, counter exhaustion and invalid timeouts. The optimized module reports zero stack bytes; callers and future adapters require separate budgets.

Source hashes and results are in `research/companion/boot-session/test-results.json`. Actual firmware call paths, FPGA guest isolation, APF command order, fitted timing and Pocket display/gameplay remain unqualified.

## Combined allocation gate (07:24 UTC)

See [firmware budget review](FIRMWARE_BUDGET_REVIEW.md): current supervisor+boot+catalog+controls needs21,327 ROM bytes, 4,943 beyond current allocation; production linker rejects it. A maximum-profile illustrative working set needs26,808 RAM bytes before stack/transport. Runtime copy dependency is now implemented/tested separately, not linked into production. Startup .data/.bss initialization remains an explicit source-identified gate. Configuration callbacks cannot be integrated safely by assuming the standalone object builds prove memory or boot readiness.

Startup gate follow-up: [actual CPU poisoned-RAM tests](FIRMWARE_STARTUP_REPAIR.md) now prove the corrected .data/.bss loops, warm/interrupted resets and stack allocation guard. Real native main reaches its early marker via production MMIO. This does not integrate the boot coordinator or its configuration callbacks. Current combined code21,395B still requires a larger measured ROM candidate.
