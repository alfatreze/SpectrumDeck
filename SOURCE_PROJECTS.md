# Source projects, licenses and reused components

Audit date: 7 December 2026 (updated for SpectrumDeck `1.0.0` release readiness from the initial 11 October 2026 inventory). The checked-in file headers and accompanying license files are the evidence for the classifications below. A repository's current license must not be substituted for the terms of an older imported file. Unspecified terms are recorded rather than guessed.

## Split license model — GPL-3.0-or-later core + MIT reusable framework

SpectrumDeck uses a **split license**:

- **Combined FPGA core & bitstreams (`GPL-3.0-or-later`):** The root [LICENSE](LICENSE) (`LICENSES/GPL-3.0.txt`) governs the combined FPGA core repository and compiled bitstreams (`alfatreze.SpectrumDeck`), aligned with the inherited GPLv3/GPLv2+ Spectrum hardware core.
- **SpectrumDeck's original reusable framework (`MIT`):** Original SpectrumDeck material is independently licensed under [LICENSES/MIT.txt](LICENSES/MIT.txt) (with per-directory `LICENSE` files in `src/companion/LICENSE`, `tools/LICENSE`, `docs/specs/LICENSE`, and `integrations/pocketsync/LICENSE`): `src/companion/` catalog/control/save/UI readers (`sd_shell.*`, `sd_m4_views.c`, `sd_save_store.*`, `sd_input_router.*`, `sd_gfx.*`); independently authored companion modules (`companion_native_integration_island`, `sd_gfx_subsystem`, `sd_sram_ctrl`, `m4_save_bram`, `sd_jtag_debug`, reset/mailbox/MMIO logic); host tools (`verdict.py`, `catalog.py`, `package_pocket_release.py`, `install_pocket_core.py`, `jtag_pocket.py`); Pocket Sync integration (`integrations/pocketsync/`); original synthetic fixtures/artwork; design implementation; and specifications (including `docs/specs/sd-catalog-contract.v1.json`). Copied reference implementations, derived fonts, inherited core modifications and third-party notices remain under their respective terms.

SpectrumDeck (`alfatreze.SpectrumDeck`) is hardware-qualified across M0–M6 on Analogue Pocket silicon with 4-corner Static Timing Analysis closure and distributed under the split-license and preserved mixed-license terms in [NOTICE.md](NOTICE.md).

## Spectrum hardware ancestry

### dave18 / OpenFPGA_ZX-Spectrum

- Source: [Pocket port](https://github.com/dave18/OpenFPGA_ZX-Spectrum), imported commit `e1c5b61163b1cc8e4bc75421dc0a64921548ec5b` (v0.7.0). SpectrumDeck operates as an independent hard fork from this imported commit and no longer tracks `dave18`'s upstream remote.
- Used: FPGA project/pin assignments, `core_top.sv`, supervisor firmware and menu/file services, Pocket packaging definitions, and the integrated Spectrum hardware tree.
- SpectrumDeck changes: corrected firmware startup/ROM initialization, generated-clock constraints, acknowledged bridge/controller transactions, guest input/reset handoff, registered download/audio/header routes, MMIO response pipeline and sector ownership.
- License evidence: no top-level license file at the imported commit. Included modules have separate notices. Integration glue, firmware, lookup data and packaging files without notices are classified **LicenseRef-Upstream-Unspecified**, not MIT. Preserve provenance and seek clarification before claiming unrestricted distribution/commercial rights for the complete core.
- The [upstream README](research/UPSTREAM_README.md) preserves source acknowledgement, ROM requirements and behavior. The source Git history is retained; historical upstream bitstreams are not new SpectrumDeck artifacts.

### MiSTer-devel / ZX-Spectrum_MiSTer and contributors

- Source: [Spectrum core](https://github.com/MiSTer-devel/ZX-Spectrum_MISTer), named by the Pocket port as its origin. Exact per-module MiSTer revisions are not reconstructed; immediate imported versions are pinned by the Pocket commit and file hashes.
- Used: Spectrum ULA/machine hardware, snapshot and tape paths, floppy controllers, memory controllers and sound expansion integration.
- Observed **GPL-2.0-or-later** headers: `u765.sv` (Gyorgy Szombathelyi), `wd1793.sv` (Viacheslav Slavinsky / Sorgelig), `saa1099.sv`, `snap_loader.sv`, `turbosound.sv`, and supporting files where stated (`mouse.v` was unused and removed from the tree).
- Observed **GPL-3.0-or-later** headers: `ula.sv`, `sdram.sv`, `ddram.sv`, `tape.sv`, and the JT12 family. Changes to these files retain their upstream terms. Full GPL texts are in `LICENSES/`.
- `tzxplayer.vhd` (**György Szombathelyi**, based on `c1530` by `darfpga`): inherited from `ZX-Spectrum_MISTer` without an inline license header (`LicenseRef-Upstream-Unspecified`); modified in SpectrumDeck M6 (`docs/issues/006`) for unhandled TZX blocks (`0x18`, `0x19`, `0x23`, `0x26`, `0x28`, `0x2B`) and zero-length underflow guards. `divmmc.v` and `gs.v` (`gs105b.mif`, disabled via `ENABLE_GENERAL_SOUND = 0`) also carry `LicenseRef-Upstream-Unspecified`.
- `sd_card.sv` (Till Harbaum / Sorgelig) states **LGPL-3.0-or-later**, rather than GPL; the LGPL and underlying GPLv3 texts are included.
- `ym2149.sv` (MikeJ / Sorgelig) contains a permissive notice with source/synthesized redistribution and non-endorsement conditions. Its exact notice is retained in the file and `LICENSES/YM2149-notice.txt`; do not assume it shares the keyboard restriction.

### Removed legacy PS/2 keyboard & mouse modules

- Unused `src/fpga/core/keyboard.sv` (Mike Stirling / Sorgelig PS/2-to-Spectrum matrix, which carried a custom non-commercial / no-fee notice) and `src/fpga/core/mouse.v` (plus `LICENSES/Keyboard-noncommercial-notice.txt`) were removed from the repository.
- SpectrumDeck handles input exclusively through its MIT-licensed companion input router (`sd_input_router`) and 40-key Virtual Keyboard, eliminating the inherited non-commercial keyboard clause.

### T80 Z80 processor

- Source: [T80](https://github.com/mist-devel/T80), originally Daniel Wallner, with MikeJ, TobiFlex, Sorgelig and other revisions identified in headers.
- Used: `src/fpga/core/T80/`, Spectrum guest Z80 execution and supporting VHDL units.
- License evidence: permissive source/synthesized redistribution notices in the files (BSD-style terms; [representative notice](LICENSES/T80-notice.txt)). The exact imported notices control; no blanket MIT conversion is made.

### PicoRV32 — Claire Xenia Wolf / YosysHQ

- Source: [PicoRV32](https://github.com/YosysHQ/picorv32).
- Used: `src/fpga/core/picovr32/picorv32.v`, the RV32 supervisor running SpectrumDeck's firmware and `320x240` companion UI.
- License: **ISC**, as stated in its header. [Notice copy](LICENSES/PicoRV32-ISC-notice.txt). SpectrumDeck's CPU fixtures exercise this real core; no separate emulator is substituted.

### JT12 / Jotego

- Source: [JT12](https://github.com/jotego/jt12).
- Used: `src/fpga/core/jt12/`, Yamaha FM sound hardware and supporting tables, integrated by the upstream Spectrum tree.
- License: **GPL-3.0-or-later** in imported source headers. Files lacking their own notice are still recorded individually; the family attribution does not invent a license for unrelated files.

### Markus Lavin memory primitives

- Source attribution: [zzzconsulting.se](https://www.zzzconsulting.se/), copyright 2018–2020 in `sprom.v` / `spram.v`.
- Used: supervisor ROM/work-RAM primitives. The ROM implementation is modified for synchronous inferred block RAM; byte-banked work RAM is retained.
- License: **GPL-3.0-or-later**; modifications retain the original notices and terms.

## Pocket framework and hardware support

### Analogue / open-fpga

- Source: [core-template](https://github.com/open-fpga/core-template), inherited via the Pocket port; [official developer documentation](https://www.analogue.co/developer/docs/openfpga).
- Used: `src/fpga/apf/`, top-level framework, bridge peripheral, pad/heartbeat controller, slot table, build identity and APF constraints. Template-derived `core_bridge_cmd.v` has been adapted in the user core; imported files without notices remain separately flagged.
- License evidence: **Analogue APF Software License Agreement**, incorporating [Pocket EULA](https://www.analogue.link/pocket-eula), in framework headers. It specifies use with Analogue products/services and contains a precedence clause referring to MIT/GPL where applicable. This is preserved verbatim, not interpreted as a blanket MIT grant. [Notice copy](LICENSES/Analogue-APF-notice.txt).
- Official documentation/template snapshots fetched for research are local-only and are not redistributed here.

### Intel / Altera generated FPGA IP

- Source: Quartus-generated PLLs, dual-port RAM wrappers, DDIO wrappers and project infrastructure already in the imported tree.
- Used: clock generation, RAM/OSD/slot buffers and DDR video output. File-level generated notices identify Intel/Altera agreements and device-use terms.
- License: **vendor-specific applicable Quartus/IP/reference-design terms**, not MIT. [Representative notice](LICENSES/Intel-IP-notice.txt); complete original headers remain in source. A generated wrapper's presence does not grant rights to distribute the Quartus toolchain or all underlying IP.

### Adam Gastineau / analogue-pocket-utils

- Source: [analogue-pocket-utils](https://github.com/agg23/analogue-pocket-utils).
- Used: imported `sync_fifo.sv`, `sound_i2s.sv`, `psram.sv` and associated Pocket utility techniques identified by their headers. The upstream README also credits memory-timing adaptations.
- License: **MIT** where the imported file says so, copyright Adam Gastineau 2022. Other unattributed timing adaptations are not automatically assigned this license.
- Pinned upstream comparison and recommendations for additional utilities: [agg23 utilities review](docs/AGG23_UTILITIES_REVIEW.md). PSRAM and FIFO match the reviewed upstream revision exactly; audio is adapted. Linked image-processing and Chip32 simulation tools are prospective references, not newly incorporated dependencies.

### OpenGateware audio mixer & filters

- Source: [OpenGateware](https://github.com/opengateware), Marcus Andrade and contributors (with MiSTer `iir_filter` / `dc_blocker` heritage by Alexey Melnikov).
- Used: `src/fpga/core/audio_mixer.sv` plus `src/fpga/core/filters/` (`filter_loader.sv`, `filters_rom.sv` under **MIT**; `audio_filters.sv`, `audio_mix.sv`, `dc_blocker.sv`, `iir_filter.sv`, `iir_filter_tap.sv` under **GPL-3.0-or-later**).

## Fonts and design references

| Project/reference | Used for | Terms and distribution |
|---|---|---|
| [Tamzen](https://github.com/sunaku/tamzen-font), Suraj N. Kurapati; derived from Scott Fial's Tamsyn | Small UI bitmap text, generated glyph maps and distributed `.bin` font strikes | Custom permissive Tamzen/Tamsyn text (`LICENSES/Tamzen-LICENSE.txt`), **not standard MIT/BSD**. Distributed alongside `tamzen-*.bin` in release packages. |
| [Departure Mono](https://departuremono.com/), Helena Zhang | SpectrumDeck title/wordmark and glyph atlas | **SIL OFL 1.1** (`LICENSES/OFL-1.1.txt`). Original font and OFL accompany editable/derived assets; no claim of MIT licensing for font data. |
| [Geist](https://github.com/vercel/geist-font), Vercel | Rejected typography experiments and historical atlas comparison | **SIL OFL 1.1** notice accompanies included derived assets. The large local research font collection is excluded. |
| ZX Spectrum+ User Guide, supplied by user from [z00m.speccy.cz](https://z00m.speccy.cz/files/ZXSpectrumPlusUserGuide.pdf) | Layout, color, illustration and information hierarchy inspiration | Copyrighted reference; no redistribution license asserted. PDF/scans are excluded; original SpectrumDeck artwork is distinct. |
| SteamDeck / SteamOS usability | Controller-first library, action tray, navigation and recovery inspiration | Reference only; no Valve source, artwork, logos or fonts are copied into the implementation. |

Original cover fixtures are illustrative, non-playable demonstration assets. Game names/metadata used in mockups do not grant redistribution rights to game software or commercial covers. No boot ROM collection or commercial game pack is included.

## Companion, plugin and development dependencies

- [spectrumdeck-pocket-sync](https://github.com/alfatreze/spectrumdeck-pocket-sync): separate SpectrumDeck plugin repository, **MIT** for its original implementation. `integrations/pocketsync/` is a source mirror; the standalone repository is its distribution source. No Pocket Sync application code is bundled here.
- [Pocket Sync](https://github.com/neil-morrison44/pocket-sync): integration host/reference only. Runtime plugin ABI was inspected; this project does not relicense the host.
- Rust plugin dependencies are declared in `integrations/pocketsync/Cargo.toml` and pinned by `Cargo.lock`: Extism PDK, Serde/serde_json, sha2, crc32fast, uuid, unicode-normalization and unicode-casefold. They are not vendored. Package licenses must accompany any future WASM redistribution as required by their pinned versions; the dependency list alone is not a completed transitive-license audit.
- Python companion primarily uses the standard library. Font preparation/QA uses separately installed fontTools; browser QA uses separately installed Playwright/Chromium. LLVM/LLD, Icarus Verilog, Verilator and Quartus are developer tools, not redistributed in this repository.
- [ZXDB](https://github.com/zxdb/ZXDB): used to generate the prebuilt ZX Spectrum control-option lookup table (`assets/controls/zxdb-controls.v1.tsv`) via `tools/build_controls_db.py`. Licensed under the **Open Data Commons Open Database License (ODbL) v1.0** (`LICENSES/ODbL-1.0.txt`). The curated per-game control overrides (`assets/controls/curated-overrides.json`) and builder/catalog tools are original SpectrumDeck work (**MIT**).
- APCA-W3 is used for design contrast measurements, not vendored as an application dependency; source URL/hash/version are recorded in `design/contrast-report.json`. Algorithm/license claims are not transferred to SpectrumDeck's runtime.
- [analogue-pocket-dev-skill](https://github.com/alfatreze/analogue-pocket-dev-skill), pinned `1ed3a710affeaf19c8ba086aaf932f2acf2d91a8`: development guidance only. The fetched skill/docs/template collection is not bundled. Its findings and evidence grades are reviewed in `docs/ANALOGUE_POCKET_SKILL_REVIEW.md`.

## Unresolved and release-specific work

1. Clarify upstream files without identifiable licenses, including firmware/integration glue and lookup/packaging data.
2. Review APF/vendor terms and combined-core obligations when distributing or adapting a synthesized bitstream.
3. Audit pinned/transitive dependency notices when packaging the plugin/desktop app.
4. Keep matching source, bundled compliance notices (`LICENSE`, `NOTICE.md`, `LICENSES/`, and `LICENSES/Tamzen-LICENSE.txt`, all bundled automatically in release ZIPs and SD card installs by `tools/package_pocket_release.py` and `tools/install_pocket_core.py`), and exact verified `.rbf_r` hashes with every release. Check [docs/AUDIT_TRAIL.md](docs/AUDIT_TRAIL.md) and [SOURCE_LICENSE_INVENTORY.json](SOURCE_LICENSE_INVENTORY.json) for historical baseline hashes.
