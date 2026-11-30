# Issue 003: Combined Companion Firmware Exceeds 16 KiB ROM

- **Status:** Resolved & hardware-fitter verified (`AT-006`): `pico_rom` and `4 × pico_ram` confirmed inferred in M0 Quartus map + fit (`202 / 308` M10K blocks, `50%` memory bits)
- **Fix Applied:**
  - Updated `src/fpga/core/core_top.sv` `pico_rom` (`sprom`) and `picoram[*].pico_ram` (`spram`) from `.aw(12)` (16 KiB) to `.aw(13)` (32 KiB).
  - Updated `src/firmware/system.ld` (`LENGTH = 32K` for `ROM` and `RAM`) and `tools/build_firmware.py` (`ROM_BYTES = 32 * 1024`).
  - Rebuilt `firmware.hex` (`14,137` bytes padded to `32,768` bytes) and verified `export_quartus_input.validate_firmware_contract()` passes (also enforced on every `make verdict` run by `tools/check_rtl_lint.py`).
- **Remaining Gate:** Confirm `8192 × 32` M10K ROM + `4 × 8192 × 8` RAM inference in M0 structural `.map.rpt` gate (KB-052/KB-058/KB-073).
