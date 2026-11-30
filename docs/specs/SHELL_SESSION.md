# Shell session and override persistence reference

Implemented 10 October 2026 as host-buildable logic. These modules emit machine requests and logical key states; they do not run the Spectrum or access APF slots. They complement the C catalog reader and rendering oracle, and leave the isolated Quartus candidate unchanged.

## Library and lifecycle

`tools/library_session.py` implements identity-based selection, five-row pages, bounded controller repeat, all/favorites/recent filters, Unicode case-insensitive search, details/release selection, native boot requests, destructive stop confirmation, dirty-edit back navigation and operation matching. Selection survives publication reorder by game UUID. Empty results have no selected row. Favorites, recent and search state are currently in RAM, not persisted settings.

The reference accepts the host decoder's complete catalog; its filter/search allocation strategy must not be copied into the firmware. The runtime needs incremental record scans and bounded result/page windows over the C reader. Search accepts text through an API; a controller keyboard is not implemented by this model.

Play requires an exact SHA-256 in an explicitly supplied qualified-release set. The original non-playable fixture format is always prohibited. Catalog extension/model metadata does not establish compatibility. A rejected launch opens details with native/manual guidance. The first real qualified media fixtures and adapter validation remain future work.

Requests carry monotonic 32-bit sequences and enter LOADING. They remain outstanding until a matching machine acknowledgement returns; stale replies are ignored. Successful Play/Boot Native must report RUNNING, while Hold Guest must report HELD. Cancellation waits for acknowledgement and cannot be resolved by a late successful launch. Timeout reports UNKNOWN and keeps the operation outstanding; it does not claim that the guest stopped or issue a second mutating command. Late status/cancellation can resolve it. Frame-count deadlines are caller-configurable and need conversion to real runtime time.

Returning to the library from a running guest requires confirmation, then HOLD_GUEST acknowledgement. Back from that confirmation resumes control only after physical neutrality. Advanced currently exposes a native boot request; ROM/model configuration, media transport and diagnostics UI are not implemented here.

## Preset edits and A/B storage

`tools/profile_store.py` uses two fixed-allocation override slots. Each is a 32-byte header plus 1 MiB payload capacity. The header (`<8sHH5I`, little endian) contains magic SDEKSAV1, major/minor 1/0, generation, JSON payload length, payload CRC32, header CRC32 and zero flags. Header CRC is computed with its own field zero. Unused allocation tail is ignored. Generation zero is reserved and wrap is rejected. Payloads contain at most 64 full-release overrides validated against the profile contract.

This is a host persistence reference, not the deployed compact binary/APF ABI. It reads complete slots and JSON on the host. A production supervisor must use bounded records, streamed validation and a measured save allocation; no 1 MiB supervisor RAM allocation is implied.

Save holds an exclusive writer lock and compares the caller's expected generation with the newest validated slot. It writes the inactive slot: invalidate header/flush → write payload/flush → write header/flush → flush directory → read back and validate. The newest valid slot is preserved until commit. A bad latest CRC falls back to the previous generation. Conflicting equal generations fail explicitly. The UI says Saved only after verified readback; failure keeps the editor's RAM state and reports Session only. A failure after commit may leave a valid newer generation even though the caller could not verify it; retry requires reloading/reconciling the generation rather than silently overwriting.

`EditSession` supplies validated apply, a 16-entry undo history, cancel, reopen-saved and save. Profile copying protects the original. Conflict/error details remain available for the UI. Invalid/missing slots fall back to no overrides; diagnostics distinguishing missing from corrupt/unreadable storage are still required for the deployed recovery interface. Filesystem flush tests are not SD/APF power-loss qualification. A killed publisher can leave `.override.lock`; inspect its PID before removing it. Overrides live outside generated library directories, so pack refresh cannot overwrite them.

## Combined controller reference

`tools/companion_session.py` connects the library, input router and edit store. Library navigation never emits guest keys. A matching successful launch applies the release's saved profile or generic fallback, takes GAME ownership and waits for neutral input. Start+Select arbitration belongs to the input router; a game Start press is not hijacked by the library model.

Escape opens LIVE_TRAY. Up/down choose an action; A triggers it (hold actions explicitly alternate Hold/Release); B closes and clears transient inputs; Y opens controls; Start opens stop confirmation. Entering another ownership surface requires neutral navigation controls, preventing the triggering chord from also activating an action. Editing suppresses guest input. Start saves; B either returns or opens discard confirmation. A confirms discard and B resumes editing. Session-only edits can apply for the current run, and explicit discard restores the prior profile. The machine command outbox remains an adapter boundary.

Tests cover selection refresh, repeat thresholds, search/favorites/empty results, fixture launch rejection, stale replies, cancel/timeout/native failures, stop confirmation, restart/readback, interruptions before and after commit, corrupt-slot fallback, generation conflicts, edit undo/cancel, source ownership, live action hold/release, session-only failures and neutral resumption.

Run the dedicated `test_profile_store.py`, `test_library_session.py` and `test_companion_session.py` suites with unittest discovery. Together with previous host suites, 58 tests pass. The next implementation gate is connecting these contracts to a bounded firmware/media adapter and actual screens after trustworthy FPGA timing and hardware readiness.
