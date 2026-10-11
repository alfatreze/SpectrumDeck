# Compact controls and keyboardless launch

Host implementation and a firmware-facing C binary reader, 10 October 2026. No runtime integration, game qualification or Pocket deployment is implied.

## Controls

`tools/compact_controls.py` compiles the validated v1 profile schema to canonical `SDCP` records and defensively decodes them. It retains profile/action identifiers and UTF-8 labels, generic or exact-release identity, joystick mode, layers, physical chords, escape settings and hold/pulse/toggle/sequence actions. Unbound actions remain available to the controller-operated action tray. The existing input router provides source ownership and release/neutral transitions; its new recipe gate excludes physical gameplay contributions during loader automation.

The maximum container is 16 KiB: 32 actions, 32 bindings, 512 aggregate sequence steps, eight layers, eight matrix keys per target, 16 steps per action and 600 frames per sequence. It does not imply that a 16 KiB buffer fits the present supervisor RAM alongside other runtime allocations. The C view reads caller-owned immutable storage without copying the decoded profile or allocating on the heap. APF transport, memory placement, paging and actual input adapter integration remain to be implemented and measured.

Logical matrix keys are row × 5 + bit, following the technical specification. `tools/spectrum_keyboard.py` names all 40 keys and models active-low selected-row reads, including simultaneous CAPS/SYMBOL SHIFT. This helper does not reproduce the upstream keyboard's ghosting network; actual guest port reads and injection must still be qualified.

## Launch execution

`tools/launch_recipes.py` validates and compiles a recipe, then provides a bounded frame-driven host executor. A recipe requires full release and ROM SHA-256 identities, machine model, file format and a total timeout. Each of at most 64 operations has explicit operand/key/duration rules. Available operations cover configuration, selected-media mount, snapshot restore, guest release, matrix press/release, frame/condition waits, tape play/stop, volume selection and finish/fail. Arbitrary CPU code, memory patches and ASCII typing are excluded.

The caller must admit the exact `(release, ROM, model, format)` tuple from an independently tested qualification registry. A recipe file cannot qualify itself. Give every launch a nonzero, unique 32-bit epoch across the adapter lifetime; never reuse it while late events could exist. Commands contain epoch and monotonic sequence. Acknowledgements must match both; condition observations must match the epoch. Adapter condition implementations must correspond to the admitted ROM/release and current launch state. A boolean supplied by a host test is not a hardware detector.

The guest must be confirmed held when launching. Configuration, media mount and snapshot restore require held state; keyboard input and tape commands require running state. Finish requires a running guest and no held recipe keys. Success returns input ownership to Game with a neutral-controller requirement. Error/cancellation immediately releases recipe keys and sends a new `HOLD_GUEST` operation; it awaits held acknowledgement. Hold failure/timeout leaves Error and the reported/unknown guest state. Late launch success cannot resolve cancellation. UI must show that stop is pending and offer recovery, rather than let a partially loaded guest run.

`fixtures/launch/synthetic-48k-tape.json` is an **unqualified template with placeholder hashes**. It waits for BOOT_READY, sends J (LOAD token), SYMBOL SHIFT+P twice (quotes), then ENTER, starts tape and waits for LOAD_COMPLETE. It does not claim this works with every tape, ROM, prompt state or keyboard scan cadence. The snapshot fixture also contains placeholder identities and is not a playable game. There is no generic 128K typing fallback.

## Binary ABI v1

All integers are little-endian. CRC-32/ISO-HDLC covers the entire container with bytes 12–15 treated as zero, so identity, counts and metadata are protected alongside payload. Reserved fields must be zero. Lengths are exact; trailing data is rejected. These are versioned reference formats, not an installed Pocket ABI.

SDCP header is 64 bytes: magic at 0, version u16 at 4, header bytes u16 at 6, total bytes u32 at 8, CRC u32 at 12, release hash at 16, flags u16 at 48 (bit 0 generic, requiring zero hash), action/binding/step counts u16 at 50/52/54, joystick mode/layers/escape frames/reserved bytes at 56–59, escape button mask u16 at 60, text bytes u16 at 62.

Sections follow contiguously: 24-byte actions, 8-byte bindings, 16-byte sequence steps, then text. Action records hold identifier/name text offsets u16, behavior and joystick bytes, frames/first-step/step-count u16, key mask u64, reserved u32. Bindings hold button mask u16, layer/action-index bytes and reserved u32. Steps hold key mask u64, joystick/reserved bytes, frames u16 and reserved u32. Text is length-prefixed UTF-8: profile ID and name first, then first-occurrence interned action IDs/names. Canonical ordering and string references are enforced by both readers. Target/button ordering is normalized to bit order.

SDLR header is 96 bytes: shared magic/version/size/CRC prefix, release hash at 16, ROM hash at 48, model/format bytes at 80/81, operation count u16 at 82, total timeout u32 at 84, reserved u32 at 88 and 92. Each 16-byte operation holds opcode/reserved bytes, argument u16, timeout u32 and key mask u64. Maximum encoded recipe is 1,120 bytes (96 + 64 × 16), within its 4 KiB admission ceiling.

Enums are the ordered tuples declared in the Python modules. Matrix masks use bits 0–39; joystick and physical button masks use the existing input-profile enum order. Do not persist rendered UI positions as bindings.

`src/companion/controls_launch.{h,c}` exposes validated, read-only action/binding/step/operation views with bounded indexed access. Opening a malformed container clears the output view. Callers must keep the input buffer immutable and alive, and check the open result before use. The C reader validates structure and semantics; it does not implement the live input scheduler, recipe executor, qualification registry or file backend.

## Commands and verification

```sh
python3 tools/compile_controls_launch.py controls fixtures/controls/qaop.json --output build/controls-launch/qaop.sdcp
python3 tools/compile_controls_launch.py recipe fixtures/launch/synthetic-48k-tape.json --output build/controls-launch/synthetic-48k-tape.sdlr
python3 tools/compile_controls_launch.py inspect build/controls-launch/qaop.sdcp
python3 -m unittest discover -s tests -p test_controls_launch.py -v
python3 tools/test_controls_launch_c.py
```

Tests cover compact preset scheduling/source ownership, maximum counts, CRC-protected identities, truncation and forged-CRC malformed records, all 40 matrix keys, simultaneous shifts, actual recipe key traces, qualification mismatch, stale/duplicate acknowledgements, epoch-mismatched conditions, cancellation, adapter/condition/command/hold failures and unsafe finish. The C reader is compared with the Python decoder under address/undefined-behavior sanitizers and compiled as a freestanding RV32I object. Exact results and hashes are archived in `research/companion/controls-launch/`.

Next integration: allocate bounded preset/recipe storage, connect C views to firmware input/launch scheduling, resolve records from catalog releases and override generations, implement acknowledged APF/core operations and ROM-specific conditions, then qualify real snapshot/tape titles and expose progress/retry/native/library recovery in the graphical shell. Existing catalog recipe/preset fields remain zero; the compiler does not silently advertise automatic launch. Existing JSON A/B host overrides are unchanged and require a separate binary storage adapter.
