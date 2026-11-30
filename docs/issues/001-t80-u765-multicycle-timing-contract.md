# Issue 001: T80 and u765 Multicycle Timing Contract

- **Status:** **CLOSED (`AT-007`, M0 Fit #3 4-corner green pass)** — 0 violations across all 16 setup/hold/recovery/removal checks (`+0.000 ns` Slow 85C setup, `+0.017 ns` Slow 0C setup, `+0.036 ns` Fast 0C hold, `+2.520 ns` recovery)
- **Observed (A2 Fit & Oct 16–28):** Full-core fit `A2` failed all 4 timing corners under strict single-cycle 112 MHz constraints (`T80` `F[6]->F[0]` `-2.787 ns`, `IR3->IncDecZ` `-10.732 ns` mapped; `u765` `byte_count/sector_size->state` and `timeout->seek` `-0.985 ns`). Subsequent `R3`–`R19` combinational rewrites all failed consumer or pre-map gates while swinging on unplaced map noise.
- **Resolution (M0 Steps 1–3 / Fit #3):**
  - `tests/formal/ce_cadence/ce_cadence.sby` (`formal-unbounded`) proved `T80pa` internal `CEN = CEN_p & ~CEN_pol` (`ic|cpu|u0|*` excluding raw `OldNMI_n`/`NMI_s` and `RESET_n`/`DIRSet`) and `ce_u765`/`ce_wd1793` (`turbo[0]==1`) strictly guarantee `>= 2` `clk_sys` cycles.
  - Narrowing the SDC NMI exclusion from `*NMI*` to `*OldNMI_n* ic|cpu|u0|*NMI_s*` kept `CEN`-gated `NMICycle` inside `t80_u0_regs`, closing Fit #3 with zero RTL changes at `77%` ALMs and `66%` M10Ks.
  - `tools/check_rtl_lint.py` enforces `# PROVED-BY:` SDC linkage and blocks reintroduction of the unsound legacy patterns.
- **Remaining Gate:** Pocket hardware boot verification of `build/core.rbf_r` (`SHA-256 efe26492...`).
