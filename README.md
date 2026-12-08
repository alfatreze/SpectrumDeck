# SpectrumDeck

A game-first ZX Spectrum (`48K`, `128K`, `+2A`, `+3`, `Pentagon`) openFPGA core (`alfatreze.SpectrumDeck`) for **Analogue Pocket** with a cover-art launcher, live in-game overlays, per-game control profiles, and hardware save states.

<p align="center">
  <img src="docs/media/boot-splash.png" alt="SpectrumDeck Boot Splash" width="240" />
  <img src="docs/media/library.png" alt="SpectrumDeck Cover-Art Library" width="240" />
  <img src="docs/media/action-tray.png" alt="SpectrumDeck Live Action Tray" width="240" />
  <img src="https://github.com/user-attachments/assets/2bf23234-21e2-46a1-8b6d-26013b519c33" alt="20261202_204732"  width="240" />

</p>

---

## Features

### Cover-Art Game Library & Details

<p align="center">
  <img src="docs/media/library.png" alt="Cover-Art Game Library" width="240" />
  <img src="docs/media/details.png" alt="Game Details and Multi-Tape Selector" width="240" />
  <img src="docs/media/loading-curtain.png" alt="Seamless Loading Curtain" width="240" />
</p>

- **ZX Spectrum+ Manual Aesthetic:** Full-screen `320×288` console launcher inspired by classic Sinclair manuals, rendered with crisp `Tamzen` bitmap typography and a `Departure Mono` wordmark.
- **224-Color Cover Artwork & Fast Navigation:** Per-cover `80×104` indexed artwork (`SDEKART1` v1.1), instant A–Z letter jump (`Select`), collection filtering (`Left`/`Right`), and fast page stepping (`L`/`R`) with direct `.tap`, `.tzx`, `.z80`, and `.sna` launch.
- **Game Details & Tape Side Selector:** Displays publisher/year notes, release path, machine model badge, and an inline **Tape / Side selector (`Left`/`Right`)** for multi-tape and dual-sided releases.
- **Seamless Launch:** Masked loading curtain streams `boot.rom` and game media without tearing or flashing the UI.

### Live In-Game Overlays & Multi-Tape Swap

<p align="center">
  <img src="docs/media/action-tray.png" alt="Bottom-Docked Action Tray" width="240" />
  <img src="docs/media/vkb.png" alt="40-Key ZX Virtual Keyboard" width="240" />
  <img src="docs/media/quick-wheel.png" alt="8-Slot Directional Quick Wheel" width="240" />
</p>

- **Bottom-Docked Action Tray (`Start + Select`):** Slides cleanly over active gameplay in both Bordered (`320×240`) and Borderless (`256×192`) display modes, keeping physical input ownership isolated from the Spectrum while open.
- **Hot `Swap Tape`:** Switch between Side 1 / Side 2 or multi-tape parts mid-game directly from the Action Tray without resetting the machine.
- **40-Key ZX Virtual Keyboard & Quick Wheel (`L`):** Tactile 4×10 ZX Spectrum matrix keyboard (`Caps Shift` and `Symbol Shift` toggles) alongside an 8-slot directional Quick Wheel (`L`) for instant in-game keys and macros.

### Per-Game Controls, Hardware Save States & Settings

<p align="center">
  <img src="docs/media/controls.png" alt="Per-Game Controls Editor" width="240" />
  <img src="docs/media/core-settings.png" alt="Global Core Settings" width="240" />
  <img src="docs/media/game-settings.png" alt="Per-Game Settings Overrides" width="240" />
</p>

- **Tailored Controls & Persistence (`controls.sav`):** Automatic per-game `CTL1` v1.2 profiles (including keyboard-driven flipper and menu games), classic presets (*Kempston*, *Sinclair I*, *Sinclair II*, *Cursor*, *QAOP+Space*, *Custom*), hold/pulse/toggle behaviors, layer shifts, and start macros — persisted in `controls.sav` (`SDEKSAV1`) with dual-generation A/B CRC32 redundancy.
- **Hardware Save States:** Integrated with both Analogue Pocket **Memories / Sleep** (`0x00A0` / `0x00A4`) and in-game **Quick Save / Quick Load** (`.ss0`), capturing Z80 CPU registers, memory paging, AY sound state, and full `128K` RAM.
- **Video, ULA+ & 13-Mode Audio FX:** Global and per-game overrides for Bordered (`320×240`) vs Borderless (`256×192`), **ULA+ palette**, CPU speed (`Original`, `7 MHz`, `14 MHz`, `28 MHz`, `56 MHz`), `YM2149`/`AY8910` PSG, `ABC`/`ACB` stereo separation, stereo mix, Pocket CRT Trinitron & LCD display modes (`0x10`, `0x30`, `0x40`, `0xE1`), and **13 Audio FX presets**:
  `Off`, `Warm`, `Room`, `Lounge`, `Chorus`, `Hall`, `Wide`, `Arcade`, `48K Speaker`, `CRT TV`, `Tape Deck`, `Slapback`, and `8-Bit Crush`.

### External Library Sync

SpectrumDeck's library is designed for external desktop/plugin publishers — including **Tau Omega** and **Pocket Sync** ([integrations/pocketsync/](integrations/pocketsync/)) — via the open [SD Catalog Contract](docs/specs/SD_CATALOG_CONTRACT.md) (`index.bin` `SDEKIDX1` v1.1/v1.2 + optional `artwork.bin` `SDEKART1` v1.1). Sync tools write directly to `Assets/spectrumdeck/alfatreze.SpectrumDeck/` while preserving `boot.rom`, `tamzen-*.bin`, and `controls.sav`.

---

## Technical Architecture

<p align="center">
  <img src="docs/media/architecture.svg" alt="SpectrumDeck Hardware Architecture" width="880" />
</p>

- **Dual-Core Single-FPGA Split:** Pairs the `T80pa` ZX Spectrum guest (`112 MHz` `clk_sys`) with a `PicoRV32` RV32IMC supervisor (`14 MHz` `clk_pico`) driving a `320×288` async-SRAM blitter and live frame-boundary overlay compositor (`56 MHz` `clk_56`).
- **Zero-Allocation Freestanding Firmware:** Built in portable C99 with zero heap allocation (`58,020 / 65,536 B` ROM, `16,400 / 32,768 B` RAM), backed by the dual-bank CRC32 persistence engine (`controls.sav`).
- **Formally Proved Clock-Domain Crossings:** All asynchronous bridges (`cdc_mailbox`, `reset_release`, audio control, and Save State transfers) are backed by SymbiYosys formal proofs tied directly to Quartus Timing Analyzer constraints (`PROVED-BY`).
- **Verification & Cyclone V Headroom:** Verified via host contract tests (`tests/host`), ASan/UBSan UI and parser fuzzing (`tests/fuzz`), dual-simulator Verilator/Icarus runs (`tests/sim`), and live GHDL `T80pa` Z80 verification (`FUSE`/`ZEX`), with unused legacy disk and General Sound blocks gated (`ENABLE_DISK_SUBSYSTEM = 0`, `ENABLE_GENERAL_SOUND = 0`) to preserve Cyclone V routing headroom.

---

## Technical References

- [TECHNICAL_SPEC.md](TECHNICAL_SPEC.md) — Hardware architecture, clock domains, memory map, and integration contracts
- [design/UI_SPEC.md](design/UI_SPEC.md) — Screen layouts, typography, palette, and controller interaction rules
- [docs/specs/SD_CATALOG_CONTRACT.md](docs/specs/SD_CATALOG_CONTRACT.md) & [docs/specs/sd-catalog-contract.v1.json](docs/specs/sd-catalog-contract.v1.json) — SD layout, container formats, `game_id` rules, and sync contract
- [docs/specs/CATALOG_READER.md](docs/specs/CATALOG_READER.md) — Bounded freestanding catalog & async continuation reader
- [docs/specs/COMPANION_ASSETS.md](docs/specs/COMPANION_ASSETS.md) — `SDEKIDX1`, `SDEKART1`, and `SDEKFNT1` binary asset formats
- [docs/specs/CONTROLS_LAUNCH.md](docs/specs/CONTROLS_LAUNCH.md) — Control profile schema, matrix mapping, and launch sequencing
- [docs/specs/NATIVE_IOCTL_SERVICE.md](docs/specs/NATIVE_IOCTL_SERVICE.md) — Cooperative native APF IOCTL transfer state machine
- [docs/architecture/NATIVE_AUDIO_CDC_CONTRACT.md](docs/architecture/NATIVE_AUDIO_CDC_CONTRACT.md) — Formal CDC mailbox bounds and audio settings crossing contract

---

## Sources, Licensing & Attribution

SpectrumDeck is an independent hard fork originally derived from `dave18/OpenFPGA_ZX-Spectrum` (`v0.7.0`) and `MiSTer-devel/ZX-Spectrum_MISTer`, preserving all upstream copyright and license notices.

SpectrumDeck (`alfatreze.SpectrumDeck`) uses a **split license**: the combined FPGA core repository and compiled bitstreams are licensed under **GPL-3.0-or-later** ([LICENSE](LICENSE)), while SpectrumDeck's original reusable companion UI, catalog contract, host tools, Pocket Sync integration, and standalone companion RTL are independently licensed under the **MIT License** ([LICENSES/MIT.txt](LICENSES/MIT.txt), with matching `LICENSE` files in `src/companion/`, `tools/`, `docs/specs/`, and `integrations/pocketsync/`). Inherited upstream FPGA modules, vendor IP, and font assets retain their respective licenses and restrictions; boot ROMs and commercial game media are excluded.

| Component / Project | Scope in SpectrumDeck | License / Terms |
|---|---|---|
| **SpectrumDeck Original Work** | `src/companion/`, companion RTL (`sd_gfx_subsystem`, `sd_sram_ctrl`, `m4_save_bram`, `sd_savestate_engine`), host tools, specs, Pocket Sync plugin & original artwork | [MIT](LICENSES/MIT.txt) |
| **[dave18/OpenFPGA_ZX-Spectrum](https://github.com/dave18/OpenFPGA_ZX-Spectrum)** | Pocket port (`e1c5b611` v0.7.0), pin assignments, supervisor base & core integration | `LicenseRef-Upstream-Unspecified` |
| **[MiSTer-devel/ZX-Spectrum_MISTer](https://github.com/MiSTer-devel/ZX-Spectrum_MISTer)** | ULA/machine hardware, snapshot/tape loaders, AY/YM2149/Turbosound, filters (`tzxplayer.vhd` upstream-unspecified) | `GPL-2.0-or-later`, `GPL-3.0-or-later`, `LGPL-3.0-or-later`, [YM2149 Notice](LICENSES/YM2149-notice.txt) |
| **[T80](https://github.com/mist-devel/T80)** | `src/fpga/core/T80/` Z80 CPU (`T80pa`) | [T80 BSD-style notice](LICENSES/T80-notice.txt) |
| **[PicoRV32](https://github.com/YosysHQ/picorv32)** | `src/fpga/core/picovr32/picorv32.v` RV32IMC supervisor CPU | [ISC](LICENSES/PicoRV32-ISC-notice.txt) |
| **[JT12](https://github.com/jotego/jt12)** | `src/fpga/core/jt12/` FM/sound hardware | [GPL-3.0-or-later](LICENSES/GPL-3.0.txt) |
| **[analogue-pocket-utils](https://github.com/agg23/analogue-pocket-utils)** | `sync_fifo.sv`, `sound_i2s.sv`, `psram.sv` | MIT |
| **[OpenGateware](https://github.com/opengateware)** | `audio_mixer.sv` & `src/fpga/core/filters/` | MIT & [GPL-3.0-or-later](LICENSES/GPL-3.0.txt) |
| **[Analogue open-fpga](https://github.com/open-fpga/core-template)** | `src/fpga/apf/` APF framework & bridge | [Analogue APF License](LICENSES/Analogue-APF-notice.txt) |
| **Intel / Altera & Markus Lavin** | Quartus PLL/BRAM/DDIO wrappers; `sprom.v` / `spram.v` | [Intel IP Notice](LICENSES/Intel-IP-notice.txt); `GPL-3.0-or-later` |
| **[Tamzen](https://github.com/sunaku/tamzen-font)** | UI bitmap fonts (`tamzen-*.bin`) | [Tamzen License](LICENSES/Tamzen-LICENSE.txt) |
| **[Departure Mono](https://departuremono.com/)** | SpectrumDeck wordmark | [SIL OFL 1.1](LICENSES/OFL-1.1.txt) |

Review [LICENSE](LICENSE), [NOTICE.md](NOTICE.md), [SOURCE_PROJECTS.md](SOURCE_PROJECTS.md), and [LICENSES/](LICENSES/) for complete component-level provenance, split-license boundaries, and distribution notices (bundled automatically in release packages).
