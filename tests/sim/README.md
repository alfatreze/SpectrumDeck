# Whole-Core & Protocol Simulation (`tests/sim/`)

Verilator-first + Icarus 4-state simulation harnesses:
- **Verilator (compiled C++)**: primary whole-core runner for Spectrum ROM boot, `ZEXDOC`/`FUSE` execution, and differential state/CRC comparisons.
- **Icarus Verilog**: short 4-state `X`-propagation and time-0 initialization checks on reset/CDC/control blocks (`always_comb` at time 0).
- **APF Protocol Monitor**: shared invariant assertions encoding hardware-validated KB rules (KB-008 1-word buffered bridge reads, KB-028 pacing, KB-255 size-table writes).
- **Vendor models**: use local Intel `altera_mf.v` (never committed) for `dcfifo`/RAM; hand-write only the PLL.
