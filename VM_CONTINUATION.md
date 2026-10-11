# VM checks and authorized continuation

Updated 11 October 2026. The user authorized checks every 15 minutes and continuation of all planned work in dependency order. For any additional Quartus fit, first report a measured duration estimate and change the same heartbeat to checks every 30 minutes. Notify on meaningful changes; stay quiet on unchanged healthy runs.

## Follow-up and reference

- Heartbeat ID: `spectrumdeck-vm-and-implementation` (15 minutes initially).
- Use `/tmp/spectrumdeck-analogue-pocket-dev-skill/SKILL.md` and relevant references. The pinned review is in `docs/ANALOGUE_POCKET_SKILL_REVIEW.md`; treat community/disputed claims as hypotheses.
- SSH: `ssh -i /Users/abel.santos/.ssh/taualpha_vm_ed25519 -p 2222 -o BatchMode=yes -o ConnectTimeout=10 taualpha@127.0.0.1`.
- Quartus: `/home/taualpha/intelFPGA_lite/25.1std/quartus/bin`, Lite 25.1std, Cyclone V `5CEBA4F23C8`.

## Active immutable candidates

02:39 UTC: sector map/post-map clock gate completed at 02:35:32 UTC; recovery worker 782403 now runs **baseline-all-corners** (Quartus STA 782711). Sector report review: capture estimated setup −0.892 / hold +0.537 ns; consumers +4.747 / +0.109 ns. Zero clock coverage gaps, but 28 input/214 output delay entries remain unreviewed. 192/193 exported files unchanged; QSF only has tool version metadata and line-ending changes, recorded with hashes/diff in `post-map-review.json`. Do not fit an unchanged revision on the basis of map success. Await the fitted baseline/strict reports, then choose a measured correction and provide the new-fit estimate/check interval as authorized.

02:24 UTC check: fit and standard STA finished. All-corner standard worst setup is −0.306 ns (Slow 85C), worst hold −0.004 ns (Slow 85C); recovery/removal/pulse-width are positive at all four corners. The original worker failed before detailed audits because `tools/run_strict_timing_audit.py` was omitted from its export. Original failure is preserved. Sector map automatically started at 02:18:55 UTC and is running. The missing helper plus repaired driver were uploaded as audit tooling only; no fitted RTL/QSF/SDC input changed. **Recovery worker PID 782403** waits for the sector map/post-map flow, then performs baseline/strict four-corner audits only against the existing fitted database. Read **`build/mmio-fit-review-recovery/status.json`** for the active audit recovery; original `build/mmio-fit-review/status.json` remains failed for provenance. Three host orchestration tests pass, including dependency preflight and refusal to recover incomplete fit/STA. No fit rerun is queued; checks stay at 15 minutes. Disk free: 1.9 GB. Next: inspect sector map gates and recovery audit results, retrieve reports and verify all 188 source hashes after completion, then choose remaining timing corrections.

Latest change at the 01:54 UTC check: baseline fit completed successfully in **01:41:15**, 0 errors/11 warnings; standard STA is active. Fitted use: 14,006 ALMs (76%), 168 RAM blocks (55%), 1,312,784 block-memory bits (42%), 14 DSPs and 2 PLLs. The skill's edition parser finds Lite 25.1std.0 with retiming/duplication/combinational physical synthesis enabled and **291 registers actually retimed**. Retrieved fit report/summary SHA-256 matches the VM; selective evidence is under `research/baseline-repair/mmio-response-repair/completed-audit-20261011-fit/`, with concise `fit-review.json`. Preliminary standard STA output includes −0.004 ns hold on `ce_7mp`; this is incomplete live output, not the final four-corner verdict. Wait for detailed endpoint audits before deciding a repair. Sector map is still waiting. No new fit has started; checks stay at 15 minutes.

1. MMIO baseline: `/tmp/spectrumdeck-mmio-response-20261011.owmmw6g6`. Read `build/mmio-fit-review/status.json`, not the earlier failed `candidate-flow-status.json`. Worker 777539 runs fit, STA, then four-corner baseline and strict audits. Fitter 777562 was routing at 79 minutes elapsed, 99.9% CPU. No timing result yet. Do not overwrite its source or constraints with the newer local revision.
2. Sector ownership: `/tmp/spectrumdeck-sector-ownership-20261011.04gd1c4f`. Read `build/queue-status.json` and subsequent candidate-flow status. Worker 778314 waits for the baseline fit/audit worker, then automatically runs map/post-map only, including after a recorded baseline failure. This candidate has 193 verified inputs and the tested slot-specific sector ownership repair. No second fitter is queued.

VM free disk was 2.0 GB. Retrieve selective reports and manifests rather than databases. Do not remove unrelated data or kill unrelated processes.

## After a run changes state

1. Inspect status, worker/process state, exit results and logs. If failed, preserve the error and investigate its cause before retrying. Successful tool exit is not timing closure.
2. Retrieve fit/STA summaries, detailed baseline/strict four-corner reports, coverage, clock waveforms, exception counts, physical synthesis/retiming evidence and verified input manifests. Store bulky reports under an ignored `completed-audit-*` directory in the appropriate research folder; publish concise machine-readable findings and documentation only.
3. Compare actual setup, hold, recovery, removal and pulse-width results, active I/O requirements and unexplained unconstrained endpoints. Identify each failing producer/consumer and clock relationship. Strict comparison diagnoses exception dependence; classify each exception before claiming acceptance.
4. Review sector-ownership mapped timing and resource changes separately. The fitted MMIO baseline cannot qualify the newer sector RTL. Preserve the production-wiring simulations and ownership cancellation limits described in `docs/SECTOR_OWNERSHIP_REPAIR.md`.
5. Select a justified correction from measured endpoints, simulate it, run map and clock/endpoint checks, then export an immutable manifest before another fit. No seed-only repetition or broad false-path workaround. Consider the dedicated supervisor clock only if actual fitted clock routing warrants it, keeping guest enables separate.
6. Before fitting, report an estimate using measured prior runs (the earlier full fit took 4h41m; the active run is incomplete, so 79 minutes is not a completed-fit estimate). Give a range and its uncertainty. Update this heartbeat to 30 minutes; do not create a duplicate.
7. Once required timing and coverage gates pass, prepare the labeled baseline hardware validation. Actual Pocket testing needs the device/user; do not infer it from simulation or assemble/deploy a failing candidate.
8. Continue the independent shell, APF/catalog transport, renderer, direct launch/native mode, controls/persistence, desktop/plugin and provider work according to `ROADMAP.md` and `TECHNICAL_SPEC.md`. Respect dependency gates; use bounded firmware and host preparation while builds run.

## Startup contract that must survive integration

02:09 UTC check: standard STA remains active at 23 minutes, 99.9% CPU; sector map still waits and disk remains 2.0 GB free. Production firmware integration boundaries were reviewed in `docs/BOOT_SESSION.md`: ROM startup is blocking; completion alone is insufficient; `0x40000024` reads transfer error but writes index; debug OSD is not guest hold. No new fit or frozen-input mutation occurred. Implement the actual adapter only with explicit asset slot/buffer ownership and measured firmware allocation.

Hardware APF setup/readiness must not wait for launcher firmware catalog initialization: Reset Exit releases the supervisor; separate guest hold persists until explicit qualified Play or native boot. Runtime deferred reload may finish with `008A` without a new cold-boot `008F`. Preserve this reviewed contract and test actual call paths, not just flags.

## Publication state

Independent preparation at the 01:39 UTC check: `src/companion/boot_session.c` implements a host-tested, freestanding RV32I boot coordinator. Read `docs/BOOT_SESSION.md` and run `tools/test_boot_session.py`. It is not integrated into firmware or FPGA wiring. Next: real load callbacks, transport cancellation/drain, independent hardware guest hold and actual call-path evidence. The baseline remained in fit at 94 minutes, 99.9% CPU; sector map remained waiting. Frozen candidate inputs were unchanged.

Public fork: https://github.com/alfatreze/SpectrumDeck, `main` at `9200457` when this note was created. Original work is MIT; inherited sources retain their respective licenses and restrictions. See `NOTICE.md`, `SOURCE_PROJECTS.md`, and the file-level inventory. Clean committed snapshot passed 96 host tests. No qualified core release exists.
