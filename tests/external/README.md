# External Independent Oracles (`tests/external/`)

Tier A verification harnesses using independent third-party Z80/ZX Spectrum test suites (`ZEXDOC`, `ZEXALL`, `FUSE` Z80 tests, Spectrum ROM diagnostics) and differential emulator comparisons.

Never commit self-authored micro-tests here; expected behavior comes strictly from external suites, published specs, or differential reference runs.

## Tooling status (local workstation)

- `ghdl` is **not installed locally** on this workstation (verified `which ghdl` absent; `/opt/homebrew` has no `ghdl` formula installed). Because the Spectrum core's CPU is VHDL `T80pa`, running local VHDL simulation for `ZEXDOC` / `ZEXALL` / `FUSE` requires installing `ghdl` (plus optionally the Yosys `ghdl` plugin for mixed Verilog/VHDL simulation). Until `ghdl` is installed locally, `tests/external/` CPU-core VHDL runs are deferred past M0.
