# SpectrumDeck SD Catalog Contract (`v1`)

**Machine-readable source of truth:** [`sd-catalog-contract.v1.json`](sd-catalog-contract.v1.json)
**Status:** Active runtime contract (external sync tools such as Tau Omega are the primary library publishers per `docs/DECISIONS.md` ADR-011).

This document defines the exact SD-card layout, binary container versions, path limits, `game_id` persistence rules, and cache-invalidation rules that the SpectrumDeck Analogue Pocket core reads at runtime. Automated host drift tests (`tests/host/test_sd_catalog_contract.py`) verify `sd-catalog-contract.v1.json` directly against the core's APF slot table, C firmware, and catalog compiler.

---

## 1. SD Card Layout

| Path on SD card | APF Slot | Owner | Sync Rule |
|---|---|---|---|
| `Assets/spectrumdeck/alfatreze.SpectrumDeck/index.bin` | `0x1000` | Sync tool | Write / merge (`SDEKIDX1` v1.2 recommended, v1.0/v1.1 accepted) |
| `Assets/spectrumdeck/alfatreze.SpectrumDeck/artwork.bin` | `0x1001` | Sync tool | Optional; write / merge (`SDEKART1` v1.1 recommended, v1.0 accepted) |
| `Assets/spectrumdeck/common/` (recommended subfolder: `Games/`) | `2` / `4` | Sync tool | Game media files referenced by `index.bin` |
| `Assets/spectrumdeck/alfatreze.SpectrumDeck/boot.rom` | `0x200` | Core / User | **Protected — never overwrite or delete** |
| `Assets/spectrumdeck/alfatreze.SpectrumDeck/tamzen-12-regular.bin` | `0x1002` | Core | **Protected — never overwrite or delete** |
| `Assets/spectrumdeck/alfatreze.SpectrumDeck/tamzen-12-bold.bin` | `0x1003` | Core | **Protected — never overwrite or delete** |
| `Assets/spectrumdeck/alfatreze.SpectrumDeck/tamzen-14-bold.bin` | `0x1004` | Core | **Protected — never overwrite or delete** |
| `Assets/spectrumdeck/alfatreze.SpectrumDeck/tamzen-20-bold.bin` | `0x1005` | Core | **Protected — never overwrite or delete** |
| `Assets/spectrumdeck/alfatreze.SpectrumDeck/controls.sav` | `0x1006` | Core (`nonvolatile`, `16 KiB`) | **Protected — never overwrite or delete** |

> **Legacy staging directory (`Assets/spectrumdeck/common/library/`):** Deprecated experimental staging layout from earlier Pocket Sync prototypes. The SpectrumDeck core **does not read** this directory; sync tools must publish directly to the live paths above.

---

## 2. Container Versions

- **`index.bin` (`SDEKIDX1`):** Major `1`. Core accepts minor `0` (`flags = 0`), minor `1` (`flags = 1` with the 248-byte `NAV1` A–Z jump and collection-name trailer), and minor `2+` (`flags` bits `0..1`, adding the `CTL1` per-game controls trailer when `flags & 2`). **Recommended:** v1.2 (`minor = 2`, `flags = 3` with `NAV1` + `CTL1`).
  - **`CTL1` per-game controls trailer (`minor >= 2`, `flags & 2`):** 16-byte header (`"CTL1"`, `count u32`, `stride u16 >= 256`, `version u16 = 1`, `reserved u32 = 0`) followed by `count` sorted 256-byte entries keyed by `gameIndex u32`: `schemeCount u8` (`1..2`), `defaultScheme u8`, `radialCount u8` (`0..8`), `macroLen u8` (`0..4`), `schemes[2]` (`12 B` label + `10 x 4 B` bindings), `layerBinds[4]` (`4 x 4 B`), `macro[4]` (`4 x 4 B`), `radial[8]` (`8 x (4 B binding + 8 B label)`), and `16 B` zeroed reserved tail.
  - **Binding kinds (`0..6`):** `0 = SD_BIND_NONE`, `1 = SD_BIND_ZX_KEY`, `2 = SD_BIND_KEMPSTON`, `3 = SD_BIND_LAYER`, `4 = SD_BIND_RADIAL`, `5 = SD_BIND_MACRO`, `6 = SD_BIND_VKB`.
  - **Built-in preset IDs (`0..4`):** `0 = Kempston`, `1 = Sinclair 1`, `2 = Sinclair 2`, `3 = Cursor`, `4 = QAOP + Space` (`5 = Custom` at runtime).
  - **Canonical prebuilt control library for sync tools:** `assets/controls/` (`curated-overrides.json` + `zxdb-controls.v1.tsv`).
- **`artwork.bin` (`SDEKART1`):** Major `1`, `80×104` max cover dimensions, row stride `80`, `256`-entry palette where indices `0–31` are reserved for UI colors and cover pixels must use indices `32–255`.
  - **Recommended (`v1.1`):** `minor = 1`, `paletteVersion = 2`, tile stride `9,008 B` (`16 B` `TILE` header + `672 B` per-cover 224-color RGB24 palette + `8,320 B` pixel payload).
  - **Accepted (`v1.0`):** `minor = 0`, `paletteVersion = 1`, tile stride `8,336 B` (`16 B` `TILE` header + `8,320 B` pixel payload using global palette).

Binary field layouts are specified in [`COMPANION_ASSETS.md`](COMPANION_ASSETS.md) and [`CATALOG_READER.md`](CATALOG_READER.md).

---

## 3. Media Path Rules & Length Limit

- Paths stored in `index.bin` must be valid UTF-8 **and CP437-encodable** (Analogue Pocket APF `0x0192` file open constraint), using POSIX `/` separators, with no leading `/`, no `\`, `:`, `//`, control characters, or `.`/`..` segments.
- Firmware (`fw_open_release_slot` in `src/firmware/main.c`) caps the **full prefixed SD path** at **`255` bytes** (`256` bytes including NUL terminator):
  - **Recommended canonical form (`common`-relative, e.g. `Games/Manic_Miner.tzx`):** Firmware prepends `/Assets/spectrumdeck/common/` (`28` bytes), leaving **`227` bytes maximum**.
  - **Accepted legacy form (`common/...` or `alfatreze.SpectrumDeck/...`):** Firmware prepends `/Assets/spectrumdeck/` (`21` bytes), leaving **`234` bytes maximum**.
- **Rule of thumb:** Keeping every stored `rel_path` at **`<= 227` bytes** in `common`-relative form (`Games/...`) is universally safe across both path forms.

---

## 4. Launchable Formats

| Format | `formatId` | Extensions | Library Launch? | APF Slot / `ioctl_index` |
|---|---|---|---|---|
| TAP | `1` | `.tap` | **Yes** | Slot `2` / `0x02` |
| TZX | `2` | `.tzx` | **Yes** | Slot `2` / `0x82` |
| Z80 | `3` | `.z80` | **Yes** | Slot `4` / `0x04` |
| SNA | `4` | `.sna` | **Yes** | Slot `4` / `0x44` |
| DSK / TRD / VHD / SZX | `5` / `6` / `7` / `8` | `.dsk`, `.trd`, `.vhd`, `.szx` | **No** (rejected inline) | — |

Sync tools may optionally copy disk/other media onto the SD card for manual core use, and should **omit non-launchable formats from `index.bin`** until library launch support is added in a future contract version.

Model IDs in release records: `48k = 1`, `128k = 2`, `pentagon = 3`.

---

## 5. `game_id` Derivation & Immutability Rule

`controls.sav` (`SDEKSAV1` v1, 16 KiB dual-generation CRC32 save store) keys up to **24** per-game control profiles strictly by the 16-byte binary `game_id` from `index.bin`.

1. **Immutability (Mandatory):** When merging into or updating an existing SD card library, a sync tool **MUST preserve the existing 16-byte `game_id`** for every game already present in `index.bin` — even if its title formatting, metadata, cover art, or release file path changes. Changing a `game_id` orphans the player's saved control bindings in `controls.sav`.
2. **New-entry derivation (Recommended):** When adding a game that is not yet in `index.bin`, derive its 16-byte `game_id` deterministically using **UUIDv5** with the SpectrumDeck namespace:
   ```text
   7f3b9a20-4c18-5d42-9c10-500000000001
   ```
   (e.g. `uuid5(NAMESPACE, canonical_title)`). The core itself treats `game_id` as an opaque 16-byte key, so any unique non-zero 16-byte UUID works provided it remains immutable once written.

---

## 6. Cache-Clearing Rule

- **After a library sync (`index.bin`, `artwork.bin`, or game files under `Assets/spectrumdeck/`):** **Clear nothing.** SpectrumDeck maintains **no persistent cache on the SD card**. Its 3-slot cover cache lives strictly in volatile FPGA Async SRAM and clears automatically whenever the core reloads. Never delete or overwrite `controls.sav`, `boot.rom`, or `tamzen-*.bin`.
- **After installing or updating core/platform metadata (`Cores/alfatreze.SpectrumDeck/*.json`, `Platforms/spectrumdeck.json`, icons, banners):** Clear Analogue Pocket OS menu caches so Pocket OS rescans metadata:
  - `System/corelist_cache.bin`
  - `System/cores_cache.bin`
  - `System/platforms_cache.bin`
  - `System/core_viewby_platform.bin`
  - `System/platform_viewby_category.bin`

---

## 7. Known Tape Player Caveats (`tzxplayer.vhd`)

Tracked in [`docs/issues/006-tzxplayer-unhandled-and-empty-blocks.md`](../issues/006-tzxplayer-unhandled-and-empty-blocks.md):

- **Unhandled blocks that desync stream parsing today:** `0x18` (CSW), `0x19` (Generalized Data), `0x23` (Jump), `0x26` (Call Sequence), `0x28` (Select Block), and `0x2B` (Set Signal Level). (`0x27` Return from Sequence has a 0-byte payload and does not desync stream alignment, though it does not return.)
- **Zero-length (`N = 0`) counter-underflow blocks:** `0x13` (Pulse Sequence), `0x21` (Group Start), `0x30` (Text Description), `0x31` (Message), `0x32` (Archive Info), `0x33` (Hardware Type), and `0x35` (Custom Info).

External sync tools are advised to strip or normalize these blocks when syncing `.tzx` files until fixed in a future RTL release.
