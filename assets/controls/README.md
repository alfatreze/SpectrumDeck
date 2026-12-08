# SpectrumDeck Prebuilt Controls Library (`assets/controls/`)

Canonical prebuilt ZX Spectrum control profiles and ZXDB hardware-control index consumed by `tools/catalog.py`, Tau Omega, and Pocket Sync (`integrations/pocketsync/`) when compiling `SDEKIDX1` v1.2 `CTL1` trailers.

## Files

| File | License | Role |
|---|---|---|
| `curated-overrides.json` | MIT (SpectrumDeck) | Hand-verified per-game `CTL1` v1.2 profiles (schemes, `layerBinds`, `radial` / Quick Actions) for 35 iconic ZX Spectrum titles |
| `zxdb-controls.v1.tsv` | **ODbL 1.0** (derived from ZXDB) | Normalized, deduplicated lookup table of ZX Spectrum software control options from [ZXDB](https://github.com/zxdb/ZXDB) |
| `README.md` | MIT (SpectrumDeck) | Format, normalization, and attribution documentation |

## Preset IDs (`SD_PRESET_*`)

Matches `src/companion/sd_save_store.h` / `src/companion/sd_save_store.c` and `docs/specs/sd-catalog-contract.v1.json`:

| ID | Name | Hardware / Key Mapping |
|---|---|---|
| `0` | `Kempston` | Kempston joystick (`Right=0, Left=1, Down=2, Up=3, Fire1=4, Fire2=5`), `X=0`, `Y=SYM`, `L=Radial`, `R=SPACE` |
| `1` | `Sinclair 1` | Interface 2 Right / Port 1 (`9=Up, 8=Down, 6=Left, 7=Right, 0=Fire`), `B=ENTER`, `X=1`, `Y=2` |
| `2` | `Sinclair 2` | Interface 2 Left / Port 2 (`4=Up, 3=Down, 1=Left, 2=Right, 5=Fire`), `B=ENTER`, `X=6`, `Y=7` |
| `3` | `Cursor` | Cursor / Protek / AGF (`7=Up, 6=Down, 5=Left, 8=Right, 0=Fire`), `B=ENTER`, `X=1`, `Y=2` |
| `4` | `QAOP+Space` | Keyboard fallback (`Q=Up, A=Down, O=Left, P=Right, SPACE=Fire`), `B=ENTER`, `X=0`, `Y=M` |
| `255` | *(None)* | Sentinel in `secondary_preset` when only one preset is mapped |

## `zxdb-controls.v1.tsv` Format

UTF-8 tab-separated table sorted ascending by `norm_title`:

```text
norm_title<TAB>primary_preset<TAB>secondary_preset<TAB>zxdb_id
```

- Filtered to ZX Spectrum hardware (`machinetype_id` in `{1, 2, 3, 4, 5, 7, 8, 9, 10, 14, 15}`) and software genres (`genretype_id` `1..69`, prioritizing games `1..33` over utilities `34..69`).
- ZXDB `tagtype_id='Q'` mapping priority: `9004` (Kempston → `0`) > `9002` (Interface 2 right → `1`) > `9003` (Cursor → `3`) > `9001` (Interface 2 left → `2`) > `9005` (Redefineable keys → `4`).
- Deduplicated across primary titles first, then non-colliding entries from ZXDB `aliases`.
- Regenerate reproducibly with:
  ```bash
  python3 tools/build_controls_db.py --sql-zip /path/to/ZXDB_mysql.sql.zip
  ```

## Title Normalization Algorithm

Implemented identically in `tools/catalog.py` (`normalize_title`) and `tools/build_controls_db.py`:

1. NFKD-normalize and strip combining diacritics, then lowercase and trim whitespace.
2. Repeatedly strip trailing parenthetical/bracket suffixes (`(1985)`, `[a1]`, `(48K)`) and trailing `- Side <n|A|B>` / `Part <n>` suffixes.
3. Strip a leading `the ` or `a ` article.
4. Keep ASCII alphanumeric characters `[a-z0-9]` only.

## `curated-overrides.json` Schema & Firmware Mapping

Each entry under `games[norm_title]` provides `title`, `zxdbId`, optional `aliases`, `primaryPreset`, `notes`, and a `controls` object matching `tools/catalog.py` (`_pack_ctl_entry`) for `CTL1` v1.2:

- `defaultScheme`: `0` or `1`
- `schemes`: 1–2 objects (`name` ≤ 11 ASCII bytes, `bindings` array of 10 Pocket buttons `[Up, Down, Left, Right, A, B, X, Y, L, R]`)
- `layerBinds`: optional 4 bindings `[A, B, X, Y]` active while holding a `{"kind": "layer"}` button
- `radial`: up to 8 Quick Wheel slots (`label` ≤ 7 ASCII bytes, `bind` binding object). Slots `0..3` also populate Quick Actions (`actions[0..3]`) in firmware (`src/companion/sd_m4_views.c`).

## Consumption by Tau Omega, Pocket Sync, and `tools/catalog.py`

1. Look up `normalize_title(game_title)` in `curated-overrides.json` (`games` keys, `title`, and `aliases`). If matched, embed the entry's rich `controls` record directly into `CTL1` (`--controls-db assets/controls` in `tools/catalog.py compile`).
2. Otherwise, look up `normalize_title(game_title)` in `zxdb-controls.v1.tsv` and synthesize a 1- or 2-scheme `CTL1` record from `(primary_preset, secondary_preset)` plus default Quick Actions (`KEY 1`, `KEY 2`, `SPACE`, `ENTER`).
3. If neither matches, omit the `CTL1` entry so firmware falls back to the player's global default preset and `controls.sav`.

## Attribution (ODbL 1.0)

`assets/controls/zxdb-controls.v1.tsv` is derived from **ZXDB** (<https://github.com/zxdb/ZXDB>), made available under the **Open Data Commons Open Database License (ODbL) v1.0** (`LICENSES/ODbL-1.0.txt`).
