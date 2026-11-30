# Formal Proofs (`tests/formal/`)

SymbiYosys (`.sby`) formal proofs for SpectrumDeck control, CDC, and enable-cadence invariants.

Rules:
- Put assertions inside the target RTL via `` `ifdef FORMAL `` include files (Yosys cannot read submodule internals through a wrapper).
- Add `memory_map -rom-only` for constant `case` lookup tables.
- Every `set_multicycle_path` or `set_false_path` in `src/fpga/core/core_constraints.sdc` must link to a passing `.sby` proof (`# PROVED-BY: tests/formal/<name>.sby`).
- Include mutant checks proving each proof fails when the guarded invariant is broken.
