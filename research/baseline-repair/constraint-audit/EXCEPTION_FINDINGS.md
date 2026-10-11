# Remaining multicycle audit

10 October 2026. This review prepares a conservative comparison after the pause-repair candidate finishes fitting. It does not alter that candidate or claim hardware qualification.

## Concrete counterexamples to hierarchy-wide allowances

| Current allowance | Source evidence | Required disposition |
|---|---|---|
| From all `ic|tape|*`, setup 2 / hold 1 | `core_top.sv:2404` instantiates `smart_tape` as `tape`. `tape.sv:447` updates its activity counter on consecutive parent edges while active. The nested tape engine also samples `old_rden`, `active` and `available` outside the `ce` condition at lines 120–139. | The whole source hierarchy is not uniformly enabled every other cycle. Inspect actual retained register matches and return ungated paths to ordinary timing. |
| To all `ic|turbosound|*`, setup 2 / hold 1 | `turbosound.sv:48` samples RESET/BDIR/BC/DI and their second-stage copies on every CLK edge. Its audio mixer pipeline at line 164 also advances every CLK edge. Only nested sound generation uses CE. `core_top.sv:816` clocks it at clk_aud (56 MHz). | Destination-wide relaxation includes single-cycle pipeline and sampling paths. Use ordinary timing unless an exact endpoint pair has a separate proof. |
| To all `ic|saa1099|*`, setup 2 / hold 1 | `saa1099.sv:54–59` samples old_wr and clears wr every parent edge. The device register write block is not gated by ce. `saa1099.sv:398–399` likewise samples the ce delay every edge, even though its output update uses the delayed enable. | A slower synthesis enable does not justify relaxing every destination in the hierarchy. |
| From/to all `ic|cpu|*`, setup 2 / hold 1 | The actual wrapper is T80pa (`T80pa.vhd:105`, internal CEN = CEN_p AND NOT CEN_pol), not T80se. T80pa updates CEN_pol on opposite phases. The fastest allowed turbo value 00001 gives alternating p/n phases on consecutive clk_sys edges (`core_top.sv:378–385`). | A uniform two-cycle rule cannot be inferred for the complete wrapper and all external consumers. Count actual endpoints and distinguish internal instruction registers, phase wrapper and crossing paths. Pause's OR into CEN_p does not bypass CEN_pol; do not claim it makes the whole CPU advance every edge. |

The first three entries are concrete source-level counterexamples. Synthesis can rename or remove registers, so TimeQuest collection counts and endpoint reports must verify the effective constraints on this particular netlist. Disk/u765 exceptions, reset/configuration false paths, CDC implementations and active I/O delays remain separate open reviews.

## Controlled comparison

`tools/run_strict_timing_audit.py` preserves the fitted database, source SDC and QSF. It prepares a copy of the APF constraint entry point with the same clocks and false paths, but removes every legacy multicycle command from the user SDC. It reports baseline and stricter setup/hold results, clock coverage and actual register counts for CPU, tape and sound scopes. A zero-sized scope fails visibly. The optional wait mode starts only after the existing candidate flow has terminated and standard STA has completed.

This comparison uses the default netlist corner and retains false paths/asynchronous groups. It cannot establish complete timing closure, CDC safety or correct external constraints. A failure reveals work to do; a pass is still only this comparison. No new fitting or bitstream assembly is triggered.

Constraint semantics reference: [Intel set_multicycle_path](https://www.intel.com/content/www/us/en/programmable/quartushelp/24.2/tafs/tafs/tcl_pkg_sdc_ver_1.5_cmd_set_multicycle_path.htm). Installed Quartus 25.1 Lite behavior and the resulting reports remain the authority for this build.

## Recovered pause-repair evidence

Nine candidate status/report/log artifacts are under `../pause-clock-repair/map-evidence/`, with a SHA256SUMS file. Synthesis succeeded and the no-clock/multiple-clock/generated-clock checks are all zero. The newly recovered post-map worst setup estimate is −11.318 ns from img_mounted[1] to ULA palette registers; this supersedes the earlier −11.648 ns estimate for the preceding candidate, without implying a routed result.

The comparison was prepared and checked locally: 44 multicycle commands are removed, every other user-SDC line is preserved, and both source SDC hashes remain unchanged. Python compilation and whitespace checks pass. This checks generation, not TimeQuest execution. The VM audit worker is PID 748861, script `/tmp/spectrumdeck-strict-audit-20261010.py`; its status is `build/strict-timing-audit/status.json` in the existing candidate directory. Its waiting state was verified while routing remained active. TimeQuest syntax, actual scope matching and report generation remain pending until that worker runs.
