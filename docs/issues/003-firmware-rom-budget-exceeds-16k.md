# Issue 003: Combined Companion Firmware Exceeds 16 KiB ROM

- **Status:** Open (blocking M1/M2 firmware integration)
- **Observed:** Combined supervisor + boot + catalog + controls RV32I firmware measured **21,395 ROM bytes** (Oct 11 measurement), exceeding the 16 KiB `sprom` (`aw=12`, 4,096 × 32-bit words) currently instantiated in `src/fpga/core/core_top.sv`. `tools/export_quartus_input.py` (`validate_firmware_contract`) enforces exact `aw` ↔ manifest capacity matching.
- **Expected:** Upgrade embedded supervisor ROM/RAM in `src/fpga/core/core_top.sv` to 32 KiB (`aw=13`, 8,192 × 32-bit words) with verified Cyclone V M10K inference (KB-052/KB-058/KB-073) and clean `build_firmware.py` manifest generation.
- **Evidence / History:** `docs/archive/baseline-repair-2026-10/FIRMWARE_BUDGET_REVIEW.md`, `docs/archive/baseline-repair-2026-10/SUPERVISOR_MEMORY_CANDIDATE.md`.
- **Next Step:** Wire 32 KiB M10K ROM/RAM in `src/fpga/core/core_top.sv` and verify M10K RAM inference in the structural map gate.
